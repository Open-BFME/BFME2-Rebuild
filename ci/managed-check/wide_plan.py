"""Deterministically partition an exact paired compile plan."""
from collections import defaultdict
from hashlib import sha256
import json
import re

from pool_protocol import source_path

OID = re.compile(r"[0-9a-f]{40}\Z")
HASH = re.compile(r"[0-9a-f]{64}\Z")
SIDES = {"parent", "candidate"}


def encoded(record):
    return (json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode("ascii")


def identity(record):
    return sha256(encoded(record)).hexdigest()


def key(row):
    return row["side"], row["tu"]


def plan(binding, rows, *, image_sha256, policy_sha256, limit=16, max_tus_per_shard=None):
    if set(binding) != {"head", "base", "tree"} or not all(
        isinstance(value, str) and OID.fullmatch(value) for value in binding.values()
    ):
        raise ValueError("wide plan requires exact head, base and tree")
    if not all(isinstance(digest, str) and HASH.fullmatch(digest) for digest in (image_sha256, policy_sha256)):
        raise ValueError("wide plan requires image and policy digests")
    if type(limit) is not int or not 1 <= limit <= 32:
        raise ValueError("wide plan requests an unavailable number of runners")
    grouped, keys = defaultdict(list), set()
    for row in rows:
        if (set(row) != {"side", "tu", "source", "contract", "weight"} or row["side"] not in SIDES
                or not source_path(row["tu"]) or not row["tu"].startswith("src/")
                or not row["tu"].lower().endswith((".c", ".cpp"))
                or type(row["weight"]) is not int or row["weight"] < 1
                or not all(isinstance(row[k], str) and HASH.fullmatch(row[k]) for k in ("source", "contract"))):
            raise ValueError("wide plan has an invalid trusted compile row")
        k = key(row)
        if k in keys:
            raise ValueError("duplicate translation unit on the same side")
        keys.add(k)
        grouped[row["tu"]].append(dict(row))
    if not grouped:
        raise ValueError("no compiler work in the wide plan")
    work = [(sum(r["weight"] for r in group), tu, sorted(group, key=key)) for tu, group in grouped.items()]
    shards = [{"index": i, "weight": 0, "compile": []} for i in range(min(limit, len(work)))]
    if max_tus_per_shard is not None:
        if type(max_tus_per_shard) is not int or max_tus_per_shard < 1:
            raise ValueError("wide plan requires a positive per-shard TU limit")
        if len(work) > len(shards) * max_tus_per_shard:
            raise ValueError("wide plan exceeds per-shard TU capacity for the requested runner limit")
    shard_tus = [0] * len(shards)
    for weight, _, group in sorted(work, key=lambda item: (-item[0], item[1])):
        candidates = (
            [s for s in shards if shard_tus[s["index"]] < max_tus_per_shard]
            if max_tus_per_shard is not None else shards
        )
        worker = min(candidates, key=lambda shard: (shard["weight"], shard["index"]))
        worker["weight"] += weight
        worker["compile"].extend(group)
        shard_tus[worker["index"]] += 1
    for shard in shards:
        shard["compile"].sort(key=key)
    return {"schema": 1, "binding": dict(binding), "image_sha256": image_sha256,
            "policy_sha256": policy_sha256, "shards": shards, "compile_rows": len(keys)}
