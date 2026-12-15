"""Check Draft promotions from protected base and candidate Git objects."""
from collections import defaultdict
import argparse
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path, PurePosixPath
import re
import sys

from cpp import Source, decode, include_sites
from header_qualified import qualified_types
from gate import encode, policy_at
from git_objects import Git, ObjectError
from rules import DRAFT, Finding, include_targets

RULE = "H7"
PROJECT_SOURCE = ("src", "include")
POSSIBLE_SPLICE = re.compile(rb"(?:\\|\?\?/)[ \t]*\r?\n")


def lookup(entries, policy):
    """Index the first-party paths used by the Windows compiler."""
    paths = {}
    for path, entry in sorted(entries.items()):
        if not entry.regular or policy.kind(path) is None:
            continue
        folded = path.casefold()
        if folded in paths:
            raise ObjectError(f"Two source paths differ only in case: {paths[folded]} and {path}.")
        paths[folded] = path
    return paths


def resolve(targets, known):
    return next((known[target] for target in targets if target in known), None)


def check_drafts(repo, policy, base, head):
    """Return actionable H7 findings. Both inputs are exact trusted binding trees."""
    deltas = tuple(repo.diff(base, head))
    removes = {change.path for change in deltas if change.path.startswith(DRAFT)
               and policy.kind(change.path) == "header" and change.old and not change.new}
    permanent = [change for change in deltas if policy.kind(change.path) == "header"
                 and not change.path.startswith(DRAFT) and change.new and change.new.regular]
    if not removes and not permanent:
        return []

    def read(oid):
        _, raw = repo.blob(oid, policy.limits["bytes_per_file"])
        if raw is None:
            raise ObjectError("A source file exceeds the size supported for the Draft check.")
        return raw

    @lru_cache(maxsize=5000)
    def parse(oid):
        try:
            return Source(decode(read(oid)), raw_strings=False)
        except UnicodeDecodeError as exc:
            raise ObjectError("A source file is not UTF-8 during the Draft check.") from exc

    def named_types(entry):
        if not entry or not entry.regular:
            return {}
        return {item.name: item.line for item in qualified_types(parse(entry.oid))
                if item.kind == "type" and not item.internal}

    promotions = defaultdict(list)
    for change in permanent:
        old_types, new_types = named_types(change.old), named_types(change.new)
        for name, line in new_types.items():
            if name not in old_types:
                promotions[name].append((change.path, line))

    findings = []
    if promotions:
        for draft_path, entry in sorted(repo.tree(head, "include/Draft")):
            if policy.kind(draft_path) != "header":
                continue
            for name in sorted(promotions.keys() & named_types(entry).keys()):
                for path, line in promotions[name]:
                    findings.append(Finding(
                        path, line, RULE, f"The permanent definition of {name} leaves {draft_path} in place.",
                        f"Delete {draft_path} in this pull request and update every file that includes it.",
                    ))

    if removes:
        before = dict(repo.tree(base, *PROJECT_SOURCE))
        after = dict(repo.tree(head, *PROJECT_SOURCE))
        old_names, new_names = lookup(before, policy), lookup(after, policy)
        removed_names = {path.casefold(): path for path in removes}
        leaves = tuple(sorted({PurePosixPath(path).name.lower().encode("ascii") for path in removes}))
        for path in sorted(new_names.values()):
            oid = after[path].oid
            raw = read(oid).lower()
            # A literal resolving to a removed header contains its filename.
            # Leave all spliced spellings to the lexer.
            if not any(leaf in raw for leaf in leaves) and not POSSIBLE_SPLICE.search(raw):
                continue
            for line, spelling, quoted in include_sites(parse(oid)):
                targets = tuple(target.casefold() for target in include_targets(path, spelling, quoted))
                removed = resolve(targets, removed_names)
                if removed is None:
                    continue
                old_target = resolve(targets, old_names)
                if old_target is not None and old_target not in removes:
                    continue
                new_target = resolve(targets, new_names)
                if new_target is not None and not new_target.startswith(DRAFT):
                    continue
                draft = old_target or removed
                findings.append(Finding(
                    path, line, RULE, f"This include still depends on the deleted Draft {draft}.",
                    "Point this include at the permanent header or remove the include if it is now unused.",
                ))
    return sorted(set(findings))


@dataclass(frozen=True, order=True)
class Dependency:
    translation_unit: str
    includer: str
    line: int
    retired_draft: str


@dataclass(frozen=True)
class VerifiedDraftScope:
    binding: object
    translation_units: tuple[str, ...]
    dependencies: tuple[Dependency, ...]
    complete: bool


def deleted_drafts(repo, policy, base, tree):
    return tuple(sorted(d.path for d in repo.diff(base, tree)
                        if d.path.startswith(DRAFT) and policy.kind(d.path) == "header" and d.old and not d.new))


def complete_scope(proof, binding, required_units, removed):
    return (
        isinstance(proof, VerifiedDraftScope) and proof.binding == binding and proof.complete is True
        and required_units is not None and required_units == tuple(sorted(set(required_units)))
        and proof.translation_units == required_units
        and proof.dependencies == tuple(sorted(set(proof.dependencies)))
        and all(e.translation_unit in required_units and e.includer.startswith(("include/", "src/"))
                and type(e.line) is int and e.line > 0 and e.retired_draft in removed for e in proof.dependencies)
    )


def check_draft_scope(repo, policy, binding, *, required_units=None, proof=None):
    from header_inventory import Result
    issues = check_drafts(repo, policy, binding.base, binding.tree)
    if issues:
        return Result(RULE, "fail", tuple(issues))
    removed = deleted_drafts(repo, policy, binding.base, binding.tree)
    if not removed:
        return Result(RULE, "pass")
    if not complete_scope(proof, binding, required_units, removed):
        return Result(RULE, "held", tuple(Finding(p, 1, RULE, "This Draft deletion needs a complete check of its former includers.",
                                                  "Wait for the dependency check to finish on this revision.") for p in removed))
    findings = tuple(sorted({Finding(i.includer, i.line, RULE, f"This include still depends on the deleted Draft {i.retired_draft}.",
                                     "Point this include at the permanent header or remove the include if it is unused.")
                             for i in proof.dependencies}))
    return Result(RULE, "fail" if findings else "pass", findings)
