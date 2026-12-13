"""Read Git objects without checking out a candidate tree."""

from collections import OrderedDict
from dataclasses import dataclass
from itertools import islice
import os
from pathlib import Path
import re
import subprocess


OBJECT_ID = re.compile(r'[a-f0-9]{40}(?:[a-f0-9]{24})?')


class ObjectError(Exception):
    """An input or Git operation could not be completed."""


@dataclass(frozen=True, slots=True)
class Entry:
    mode: str
    oid: str

    @property
    def regular(self):
        return self.mode == '100644'


@dataclass(frozen=True, slots=True)
class Delta:
    path: str
    old: Entry | None
    new: Entry | None


def pathname(raw):
    return raw.decode('utf-8', 'surrogateescape')


class Git:
    def __init__(self, root):
        self.command = [
            'git', '-c', f'core.hooksPath={os.devnull}', '-c', 'core.quotePath=true',
            '-c', f'diff.orderFile={os.devnull}', '-c', 'protocol.allow=never',
            '-c', 'protocol.ext.allow=never', '--no-replace-objects',
            '-C', str(Path(root).resolve()),
        ]
        self.env = {key: os.environ[key] for key in (
            'HOME', 'PATH', 'SYSTEMROOT', 'TMP', 'TEMP', 'TMPDIR',
        ) if key in os.environ}
        self.env.update(LC_ALL='C', GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_OPTIONAL_LOCKS='0', GIT_TERMINAL_PROMPT='0', GIT_NO_LAZY_FETCH='1')
        self.reader = None
        self.sizer = None
        self._blobs = OrderedDict()
        self._trees = OrderedDict()
        self._diffs = OrderedDict()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self._blobs.clear()
        self._trees.clear()
        self._diffs.clear()
        for proc in (self.reader, self.sizer):
            if proc is not None:
                proc.stdin.close()
                proc.stdout.close()
                proc.wait()

    def run(self, *args):
        result = subprocess.run(self.command + list(args), env=self.env,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        if result.returncode:
            raise ObjectError(f'Git {args[0]} could not read the requested objects.')
        return result.stdout

    def tree_oid(self, rev):
        oid = self.run('rev-parse', '--verify', '--end-of-options',
                       rev + '^{tree}').decode('ascii').strip()
        # Only resolved tree IDs can key cached lookups. Always resolve refs afresh.
        self._trees.setdefault(oid, {})
        self._trees.move_to_end(oid)
        if len(self._trees) > 8:
            self._trees.popitem(last=False)
        return oid

    def tree(self, rev, *paths):
        raw = self.run('ls-tree', '-r', '-z', rev, '--', *paths)
        for item in raw.split(b'\0')[:-1]:
            details, path = item.split(b'\t', 1)
            mode, _, oid = details.decode('ascii').split()
            yield pathname(path), Entry(mode, oid)

    def diff(self, base, head):
        raw = self._diffs.get((base, head))
        if raw is None:
            raw = self.run('diff-tree', '-r', '--raw', '-z', '--no-commit-id',
                           '--no-renames', '--no-ext-diff', '--no-textconv',
                           '--ignore-submodules=none', '--no-abbrev', base, head, '--')
            if base in self._trees and head in self._trees and len(raw) <= 65536:
                self._diffs[base, head] = raw
                if len(self._diffs) > 4:
                    self._diffs.popitem(last=False)
        fields = raw.split(b'\0')[:-1]
        for meta, path in zip(fields[::2], fields[1::2], strict=True):
            oldmode, newmode, old, new, _ = meta[1:].decode('ascii').split()
            yield Delta(pathname(path),
                        Entry(oldmode, old) if oldmode != '000000' else None,
                        Entry(newmode, new) if newmode != '000000' else None)

    def object_process(self, mode):
        return subprocess.Popen(
            self.command + ['cat-file', mode], env=self.env,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )

    @staticmethod
    def _request(proc, oids):
        proc.stdin.write(b''.join(oid.encode('ascii') + b'\n' for oid in oids))
        proc.stdin.flush()

    @staticmethod
    def blob_info(proc, oid):
        info = proc.stdout.readline().split()
        if len(info) != 3 or info[0].decode('ascii') != oid or info[1] != b'blob':
            raise ObjectError('A tracked Git blob could not be read.')
        return int(info[2])

    def blob(self, oid, limit):
        key = oid, limit
        if key not in self._blobs:
            self._remember(key, self.read_blob(oid, limit))
        self._blobs.move_to_end(key)
        return self._blobs[key]

    def _remember(self, key, value):
        self._blobs[key] = value
        if len(self._blobs) > 8192:
            self._blobs.popitem(last=False)

    def blobs(self, oids, limit):
        """Pipeline small groups, draining both pipes before yielding to callers."""
        # Seven full SHA-256 requests fit in even a 512-byte pipe. Git may
        # block writing the first response while we're still sending input.
        pending = iter(oids)
        while group := tuple(islice(pending, 7)):
            missing = tuple(oid for oid in dict.fromkeys(group) if (oid, limit) not in self._blobs)
            if missing:
                results = self._read_blobs(missing, limit)
                for oid, result in zip(missing, results, strict=True):
                    self._remember((oid, limit), result)
            for oid in group:
                yield self.blob(oid, limit)

    def read_blob(self, oid, limit):
        return self._read_blobs((oid,), limit)[0]

    def _read_blobs(self, oids, limit):
        if any(not OBJECT_ID.fullmatch(oid) for oid in oids):
            raise ObjectError('A tracked Git blob could not be read.')
        try:
            return self._exchange(oids, limit)
        except BaseException:
            # A grouped request can fail with replies still queued. Never let a
            # later read consume them; restart both processes on next use.
            self._discard()
            raise

    def _discard(self):
        for proc in (self.reader, self.sizer):
            if proc is not None:
                proc.kill()
                for stream in (proc.stdin, proc.stdout):
                    try:
                        stream.close()
                    except OSError:
                        pass
                proc.wait()
        self.reader = self.sizer = None

    def _exchange(self, oids, limit):
        if self.sizer is None:
            self.sizer = self.object_process('--batch-check')
        self._request(self.sizer, oids)
        sizes = [(oid, self.blob_info(self.sizer, oid)) for oid in oids]
        wanted = [oid for oid, size in sizes if size <= limit]
        if wanted:
            if self.reader is None:
                self.reader = self.object_process('--batch')
            self._request(self.reader, wanted)
        return [(size, self._contents(oid, size) if size <= limit else None) for oid, size in sizes]

    def _contents(self, oid, size):
        if self.blob_info(self.reader, oid) != size:
            raise ObjectError('Git returned conflicting blob sizes.')
        data = self.reader.stdout.read(size)
        if len(data) != size:
            raise ObjectError('A tracked Git blob was truncated.')
        if self.reader.stdout.read(1) != b'\n':
            raise ObjectError('Git returned an invalid blob record.')
        return data

    def ledger_oid(self, tree, path='config/map.json', *, optional=False):
        records = self._trees.get(tree, {})
        if path not in records:
            records[path] = dict(self.tree(tree, path)).get(path)
        record = records[path]
        if record is None and optional:
            return None
        if record is None or not record.regular:
            raise ObjectError(f'The base ledger {path} is missing or not a regular file.')
        return record.oid

