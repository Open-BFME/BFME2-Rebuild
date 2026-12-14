"""Trusted transport client and native-judge input adapter for compiler-only Boat jobs."""
import hashlib
import io
import json
import os
import re
import subprocess
import tarfile
import tempfile
import time
from pathlib import Path

from gitrepo import Git
from pool_protocol import (MAX_DIAGNOSTICS, MAX_FILE, MAX_FILES, MAX_OBJECT, MAX_SOURCE, ProtocolError,
                           VERSION, check_object, decode, digest, encode, pack_sources, relative, safe_diagnostics, source_path)
from pool_worker import (MAX_HEADERS, MAX_PLAN, MAX_REQUEST, PATH_ENV, PLAIN_ENV, json_bytes,
                         read_regular)

MAX_REPLY = (MAX_OBJECT * 4 // 3 + 400_000) * MAX_PLAN + 4096
WIN = re.compile(r"^Z:[\\/](.+)$", re.I)


def projection(git, commit):
    """Build a compiler-only payload from exact Git blobs. Read archives as data."""
    raw = git.run("archive", "--format=tar", commit, "--", "src", "include").stdout
    if len(raw) > MAX_SOURCE + 12 * 1024**2:
        raise ProtocolError("Source projection exceeds its archive size limit.")
    encoded, hashes, names, object_names, total = {}, {}, set(), set(), 0
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
        for entry in archive:
            path = entry.name
            if not source_path(path):
                continue
            if not entry.isfile() or path.casefold() in names or not 0 <= entry.size <= MAX_FILE:
                raise ProtocolError("Source projection has an unsupported entry.")
            total += entry.size
            if total > MAX_SOURCE or len(encoded) >= MAX_FILES:
                raise ProtocolError("Source projection exceeds its size limit.")
            names.add(path.casefold())
            if path.startswith("src/") and Path(path).suffix.lower() in {".c", ".cpp"}:
                object_name = path.replace("/", "_").casefold()
                if object_name in object_names:
                    raise ProtocolError("Two translation units share a native judge artifact name.")
                object_names.add(object_name)
            with archive.extractfile(entry) as stream:
                data = stream.read(MAX_FILE + 1)
            if len(data) != entry.size:
                raise ProtocolError("Incomplete source blob in Git archive.")
            encoded[path] = encode(data)
            hashes[path] = digest(data)
    return encoded, hashes


class TrustedPaths:
    def __init__(self, roots, git_blobs):
        self.roots = {alias: Path(path).resolve(strict=True) for alias, path in roots.items()}
        self.order = sorted(self.roots, key=lambda a: -len(self.roots[a].parts))
        self.git_blobs = git_blobs
        self.hashes = {}

    def portable(self, flag_path):
        match = WIN.fullmatch(flag_path)
        if not match:
            raise ProtocolError("Compiler path is outside the approved toolchain.")
        actual = Path("/" + match[1].replace("\\", "/")).resolve(strict=True)
        for alias in self.order:
            root = self.roots[alias]
            if actual == root:
                return alias
            if actual.is_relative_to(root):
                value = actual.relative_to(root).as_posix()
                if relative(value):
                    return alias + "/" + value
        raise ProtocolError("Compiler path is outside the approved toolchain.")

    def plan(self, judge, tu, raw, dl):
        text = judge.effective_source(tu, raw.decode("utf-8-sig", "replace").replace("\r\n", "\n").replace("\r", "\n"))
        flags, env, _roots = judge.compile_settings(text)
        base = judge.compiler_base(text)
        plan_flags = [f"-I@{self.portable(arg[2:])}" if arg.startswith("-I") and WIN.fullmatch(arg[2:])
                      else arg for arg in flags]
        portable_env = {}
        for name in PATH_ENV:
            if env.get(name):
                portable_env[name] = [self.portable(path) for path in env[name].split(";") if path]
        for name in PLAIN_ENV:
            if env.get(name):
                portable_env[name] = env[name]
        return {"tu": tu, "source": dl, "flags": base + ["-showIncludes", *plan_flags, "-Iinclude"],
                "env": portable_env, "contract": judge.compilation_contract(flags, env, base)}

    def dependency(self, record):
        if (not isinstance(record, list) or len(record) != 3 or not relative(record[1])):
            raise ProtocolError("Invalid compiler dependency record.")
        alias, rel, expected = record
        if alias == "source":
            if self.git_blobs.get(rel) != expected or rel not in self.git_blobs:
                raise ProtocolError("Compiler dependency differs from the reviewed source projection.")
            return alias, rel
        if alias not in self.roots:
            raise ProtocolError("Compiler dependency is outside the approved toolchain.")
        root = self.roots[alias]
        path = (root / rel).resolve(strict=True)
        if not path.is_relative_to(root):
            raise ProtocolError("Compiler dependency is outside the approved toolchain.")
        info = path.stat()
        key = (path, info.st_mtime_ns, info.st_size)
        if key not in self.hashes:
            self.hashes[key] = digest(read_regular(path, MAX_FILE))
        if self.hashes[key] != expected:
            raise ProtocolError("Compiler dependency differs from the approved toolchain.")
        return alias, rel
