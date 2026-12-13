"""Bounded Git reads for the protected inputs of a single private build."""
from copy import copy
import re


LEDGERS = frozenset(("map.json", "symbols.json", "header_manifest.json"))
MAX_BYTES = 160 * 1024**2


def shard_repository(Git, path, sha, config=LEDGERS):
    """Keep immutable Git output for only the fixed configuration of this private shard."""
    # A ref can move between requests. Only the admitted, full commit ID
    # can identify input bytes for the lifetime of this private repository.
    wanted = ({f"{sha}:config/{name}" for name in LEDGERS.intersection(config)}
              if re.fullmatch(r"[0-9a-f]{40}", sha) else set())

    class ShardGit(Git):
        def __init__(self):
            self.blobs = {}
            self.remaining = MAX_BYTES
            super().__init__(path, initialize=True)

        def release_ledgers(self):
            self.blobs.clear()
            self.remaining = 0

        def run(self, *args, **options):
            # data_entry still checks the size and writes a private file for every request.
            if options or len(args) != 3 or args[:2] != ("cat-file", "blob") or args[2] not in wanted:
                return super().run(*args, **options)
            key = args[2]
            if key in self.blobs:
                return copy(self.blobs[key])
            result = super().run(*args)
            if result.returncode == 0 and self.remaining and len(result.stdout) <= self.remaining:
                self.blobs[key] = copy(result)
                self.remaining -= len(result.stdout)
            return result

    return ShardGit()
