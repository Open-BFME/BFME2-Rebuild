"""The eight source-policy checks. Inputs are Git blobs and trusted policy."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache
import hashlib
import json
from pathlib import Path, PurePosixPath
import posixpath
import re

from cpp import SPLICE, Source, decode, include_sites, matching
import debt_inventory
from definitions import IDENT, NOT_NAMES, definitions, functions, type_sites
from git_objects import ObjectError
import name_table
import ratchets
import rva_regions
import void_abi


REGULAR = 'Keep the change as a regular, non-executable UTF-8 source or header file.'
SCOPE = 'Keep this pull request in existing C/C++ source and eligible headers. Ask a maintainer for other changes.'
FORBIDDEN_FIX = 'Use ordinary C/C++ and the declared symbol. Ask a maintainer about an existing approved exception.'
C_LINKAGE_FIX = ('Use C++ linkage. A C name the ledger puts on a C++ object is a ledger error: file a ledger request '
                 'with the C++ name, or with the evidence that the object is a .c file.')
PROMOTION_FIX = 'Keep this pull request to one item. Move every Draft includer to the permanent header.'
BAD_TEXT = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\x85\u2028\u2029]")
FILE_COMPONENT = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.+-]*')
WINDOWS_DEVICE = re.compile(r'(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])(?:\.|$)', re.I)
DRAFT = 'include/Draft/'


@dataclass(frozen=True, order=True)
class Finding:
    path: str
    line: int
    rule: str
    message: str
    remedy: str


@dataclass
class Edit:
    path: str
    old: Source
    new: Source
    old_exists: bool
    new_exists: bool
    new_raw: bytes = b''

    def added_lines(self):
        differ = SequenceMatcher(None, self.old.lines, self.new.lines)
        return {n + 1 for tag, _, _, start, stop in differ.get_opcodes()
                if tag != 'equal' for n in range(start, stop)}


class Policy:
    def __init__(self, values):
        self.limits = values['limits']
        if any(type(self.limits[k]) is not int or self.limits[k] < 1 for k in (
             'changed_paths', 'bytes_per_file', 'changed_source_bytes', 'source_files',
            'path_characters', 'component_characters',
        )):
            raise ObjectError('A trusted gate limit is invalid.')
        self.source = tuple(values['source_extensions'])
        self.header = tuple(values['header_extensions'])
        self.vendored = tuple(values['vendored_prefixes'])
        self.forbidden_source_prefixes = tuple(values.get('forbidden_source_prefixes', ()))
        self.annotations = re.compile(values['annotation_pattern'])
        self.compiler_controls = re.compile(values['compiler_directive_pattern'])
        self.addable_controls = frozenset(values.get('compiler_directive_additions', ()))
        self.allowed_pragmas = {scope: frozenset(names) for scope, names in values['allowed_pragmas'].items()}
        self.runtime_names = frozenset(values.get('runtime_function_names', ()))
        self.platform_names = frozenset(values.get('platform_function_names', ()))
        self.approved = {path: Counter(allowances)
                         for path, allowances in values['approved_forbidden'].items()}
        self.address = re.compile('(?:' + '|'.join(values['address_identifiers']) + ')')
        self.comment = {label: re.compile(expr, re.I)
                        for label, expr in values['comment_patterns'].items()}

    def kind(self, path):
        ext = PurePosixPath(path).suffix.lower()
        if path.startswith('src/') and ext in self.source:
            return 'source'
        if path.startswith('include/') and ext in self.header:
            return 'header'
        return None

    def valid_path(self, path):
        return len(path) <= self.limits['path_characters'] and all(
            len(part) <= self.limits['component_characters'] and FILE_COMPONENT.fullmatch(part)
            and not part.endswith('.') and not WINDOWS_DEVICE.match(part)
            for part in path.split('/')
        )


class Comparison:
    def __init__(self, repo, policy, index, base, head):
        self.repo, self.policy, self.index = repo, policy, index
        self.base, self.head = base, head
        self.deltas = sorted(repo.diff(base, head), key=lambda item: item.path)
        self.edits = {}
        self.uninspectable = False
        self.reference_units = None

    def snapshot(self, names=None, *, deleted=None):
        self.index.move(self.base, names, deleted=deleted)
        return self.index


def g1(ctx):
    """Source/header scope, mode, encoding, and byte/path budgets."""
    limits = ctx.policy.limits
    out = []
    if len(ctx.deltas) > limits['changed_paths']:
        out.append(Finding(ctx.deltas[limits['changed_paths']].path, 1, 'G1',
                           f'{len(ctx.deltas)} changed paths exceed the limit of {limits["changed_paths"]}.',
                           'Split the change into smaller pull requests.'))
    total = 0
    for delta in ctx.deltas:
        path, old, new = delta.path, delta.old, delta.new
        kind = ctx.policy.kind(path)
        problem = None
        if kind is None:
            problem = 'This path is maintainer-owned or outside the eligible source and header roots.'
        elif (matched := next((p for p in ctx.policy.forbidden_source_prefixes
                               if path.casefold().startswith(p.casefold())), None)):
            problem = f'This path is under a non-game tool tree ({matched}) and is not linked into game.dat.'
        elif not ctx.policy.valid_path(path):
            problem = 'The path does not follow compiler CI filename limits.'
        elif kind == 'source' and not old:
            problem = 'This change adds a source translation unit.'
        elif kind == 'source' and not new:
            problem = 'This change deletes an existing source translation unit.'
        elif kind == 'header' and not old and path.startswith(DRAFT):
            problem = 'This change adds a Draft header.'
        elif kind == 'header' and not new and not path.startswith(DRAFT):
            problem = 'This change deletes a permanent header.'
        if problem:
            out.append(Finding(path, 1, 'G1', problem, SCOPE))
            # Still inspect allowed source suffixes for history and contributor feedback.
            if kind is None:
                continue
        if any(entry and not entry.regular for entry in (old, new)):
            ctx.uninspectable = True
            out.append(Finding(path, 1, 'G1', 'The path has a non-source Git file mode.', REGULAR))
            continue
        limit = limits['bytes_per_file']
        new_size, new_raw = ctx.repo.blob(new.oid, limit) if new else (0, b'')
        total += new_size
        if total > limits['changed_source_bytes']:
            out.append(Finding(path, 1, 'G1', f'Changed source exceeds {limits["changed_source_bytes"]} bytes.',
                               'Split the change into smaller pull requests.'))
            ctx.uninspectable = True
            break
        if new_raw is None:
            ctx.uninspectable = True
            out.append(Finding(path, 1, 'G1', f'The file exceeds {limit} bytes.', 'Keep the file within the source size limit.'))
            continue
        old_raw = ctx.repo.blob(old.oid, limit)[1] if old else b''
        if old_raw is None:
            ctx.uninspectable = True
            out.append(Finding(path, 1, 'G1', f'The base file exceeds the inspectable limit of {limit} bytes.',
                               'Ask a maintainer to review the oversized base file.'))
            continue
        sources = []
        for raw in (old_raw, new_raw):
            try:
                content = decode(raw)
            except UnicodeDecodeError as error:
                out.append(Finding(path, raw.count(b'\n', 0, error.start)+1, 'G1', 'The blob is not UTF-8.', REGULAR))
                break
            invalid = BAD_TEXT.search(content)
            if invalid:
                out.append(Finding(path, content.count('\n', 0, invalid.start()) + 1, 'G1',
                                   'The blob contains a control character or unsupported line separator.', REGULAR))
                break
            sources.append(Source(content, raw_strings=False))
        if len(sources) == 2:
            ctx.edits[path] = Edit(path, *sources, old is not None, new is not None, new_raw)
        else:
            ctx.uninspectable = True
    out.extend(moved_bodies(ctx))
    return out


def moved_bodies(ctx):
    """Refuse literal cross-file moves of explicitly defined external functions."""
    edits = [edit for edit in ctx.edits.values()
             if ctx.policy.kind(edit.path) == 'source'
             and edit.old_exists and edit.new_exists]
    if len(edits) < 2:
        return
    old_owners, new_owners = defaultdict(set), defaultdict(dict)
    for edit in edits:
        if edit.old.ordered == edit.new.ordered:
            continue
        old = {key for key, _ in functions(edit.old)}
        new = dict(functions(edit.new))
        for removed in old - new.keys():
            old_owners[removed].add(edit.path)
        for added in new.keys() - old:
            new_owners[added][edit.path] = new[added]
    for key in old_owners.keys() & new_owners.keys():
        for path, line in new_owners[key].items():
            old = sorted(old_owners[key] - {path})
            if old:
                name = key[0]
                yield Finding(path, line, 'G1', f'Function {name} moved from {old[0]}.',
                              f'Restore its body in {old[0]}. Request an owner change through the ledger process.')


def annotations(source, policy):
    return [(c.line, source.lines[c.line-1]) for c in source.comments
            if c.kind == 'line' and c.end_line == c.line
            and policy.annotations.match(source.lines[c.line-1])]


def paired_surplus(before, after):
    """Each appearance is (line, value). Report unmatched appearances in stable order."""
    remaining = Counter(value for _, value in before)
    for line, value in after:
        if remaining[value]:
            remaining[value] -= 1
        else:
            yield line, value


def compiler_controls(source, policy):
    # Compiler readers use physical lines, even inside a block comment or
    # a continued C++ comment. Do not filter these through the C++ lexer.
    return [(line, text) for line, text in enumerate(source.lines, 1)
            if policy.compiler_controls.fullmatch(text)]


def standalone_control(source, line):
    """True when physical LINE is a whole // comment of its own above the first C/C++ token.

    The build driver reads SDK opt-ins from physical lines, so it also reads one
    inside a block comment or continued from a previous line comment. Only a
    standalone line comment means the same to a reader and to the compiler.
    """
    if source.tokens and source.tokens[0].line <= line:
        return False
    return any(c.kind == 'line' and c.line == c.end_line == line and c.value == source.lines[line - 1]
               for c in source.comments)


def _raw_line_has_cr(raw, line_number):
    if not raw:
        return False
    raw_lines = raw.splitlines(keepends=True)
    if not 1 <= line_number <= len(raw_lines):
        return False
    return b"\r" in raw_lines[line_number - 1]


def changed_compiler_controls(edit, policy):
    old, new = (compiler_controls(source, policy) for source in (edit.old, edit.new))
    before, after = [text for _, text in old], [text for _, text in new]
    restore = "Restore the original compiler directive. Ask a maintainer for compiler setting changes."
    if before != after:
        added = list(paired_surplus(old, new))
        removed = list(paired_surplus(new, old))
        is_non_vendored_source = (
            policy.kind(edit.path) == 'source'
            and edit.old_exists and edit.new_exists
            and not any(edit.path.startswith(prefix) for prefix in policy.vendored)
        )
        before_set = {t.rstrip(" \t") for t in before}
        accepted_added_lines = set()
        seen_added = set()
        rejected_added = []
        guard_failed = False
        for line, text in added:
            canon = text.rstrip(" \t")
            if canon in policy.addable_controls:
                if text != canon:
                    guard_failed = True
                    yield Finding(edit.path, line, "G2",
                                  f"SDK directive {canon} must not have trailing whitespace.",
                                  f"Write {canon} with no trailing spaces or tabs.")
                elif not is_non_vendored_source:
                    guard_failed = True
                    yield Finding(edit.path, line, "G2",
                                  f"SDK directive {canon} may only be added to an existing non-vendored C/C++ source file.",
                                  "Move the SDK directive to the .cpp/.c source file that needs it.")
                elif canon in before_set or canon in seen_added:
                    guard_failed = True
                    yield Finding(edit.path, line, "G2",
                                  f"Duplicate SDK directive {text}.",
                                  "Keep at most one copy of each SDK directive per source file.")
                elif _raw_line_has_cr(edit.new_raw, line):
                    guard_failed = True
                    yield Finding(edit.path, line, "G2",
                                  f"SDK directive {text} must use LF line endings (not CRLF).",
                                  "Convert the directive line to LF line endings.")
                elif not standalone_control(edit.new, line):
                    guard_failed = True
                    yield Finding(edit.path, line, "G2",
                                  f"SDK directive {canon} must be a line of its own before the first C/C++ token.",
                                  f"Put {canon} alone on a line at the top of the file, above any code or block comment.")
                else:
                    seen_added.add(canon)
                    accepted_added_lines.add(line)
            else:
                rejected_added.append((line, text))
        after_existing = [text for line, text in new if line not in accepted_added_lines]
        if not rejected_added and not guard_failed and not removed and before != after_existing:
            first = next(i for i, (a, b) in enumerate(zip(before, after_existing)) if a != b)
            existing_new = [(line, text) for line, text in new if line not in accepted_added_lines]
            yield Finding(edit.path, existing_new[first][0], "G2", "Compiler directives changed order.", restore)
        for direction, changes in (("added or changed", rejected_added), ("removed (base line)", removed)):
            for line, _ in changes:
                yield Finding(edit.path, line, "G2", f"A protected compiler directive was {direction}.", restore)
        if rejected_added or removed or before != after_existing or len(accepted_added_lines) != len(added):
            return
    # The build driver also treats this raw substring anywhere in a file
    # as enabling STLport. Match its actual boolean without reserving
    # unrelated prose occurrences when the setting is already enabled.
    mentions = [[line for line, text in enumerate(source.lines, 1) if "// stlport" in text]
                for source in (edit.old, edit.new)]
    if bool(mentions[0]) != bool(mentions[1]):
        line = (mentions[1] or mentions[0])[0]
        location = "" if mentions[1] else " (base line)"
        yield Finding(edit.path, line, "G2", f"The STLport compiler setting changed{location}.", restore)


def g2(ctx):
    """Keep compiler controls, generated annotations and existing anchors."""
    for edit in ctx.edits.values():
        yield from changed_compiler_controls(edit, ctx.policy)
        old, new = (annotations(source, ctx.policy) for source in (edit.old, edit.new))
        old_sequence = [text for _, text in old]
        new_sequence = [text for _, text in new]
        if old_sequence == new_sequence:
            if old_sequence:
                yield from changed_anchors(edit, old, new)
            continue
        if Counter(old_sequence) == Counter(new_sequence):
            mismatch = next(i for i, (left, right) in enumerate(zip(old_sequence, new_sequence))
                            if left != right)
            yield Finding(edit.path, new[mismatch][0], 'G2', 'Generated annotations changed order.',
                          'Restore their original order and keep each record above its function body.')
            continue
        added = list(paired_surplus(old, new))
        removed = list(paired_surplus(new, old))
        for direction, lines in (('added or changed', added), ('removed', removed)):
            for line, text in lines:
                label = text.lstrip().removeprefix('//').strip().split(':', 1)[0].split(maxsplit=1)[0]
                location = ' (base line)' if direction == 'removed' else ''
                fix = ('Restore the removed annotation verbatim.' if direction == 'removed'
                       else 'Remove this new annotation or restore the original verbatim.')
                yield Finding(edit.path, line, 'G2', f'A generated {label} annotation was {direction}{location}.',
                              f'{fix} Route ownership or name changes through a ledger request.')


def changed_anchors(edit, old, new):
    def owners(source, markers):
        # Bind uniquely located recognizable definitions to the row marker
        # above them. Header provenance and other markers are irrelevant.
        row_markers = [(line, text) for line, text in markers
                       if text.lstrip().removeprefix('//').lstrip().startswith('FUNCTION:')]
        line_map = defaultdict(list)
        definitions_in_order = sorted((line, key) for key, line in functions(source, include_internal=True))
        cursor = 0
        for line, key in definitions_in_order:
            while cursor < len(row_markers) and row_markers[cursor][0] < line:
                cursor += 1
            # Retain only the declaration head so body edits do not mask
            # movement of a marker past the same function declaration.
            name, payload = key
            brace = payload.index('{')
            line_map[(name, payload[:brace])].append((cursor-1, line))
        return line_map, [marker_owner(text) for _, text in row_markers]

    if not any('FUNCTION:' in text for _, text in old):
        return
    before, _ = owners(edit.old, old)
    after, records = owners(edit.new, new)
    record_counts = Counter(records)
    for key in before.keys() & after.keys():
        if len(before[key]) != 1 or len(after[key]) != 1:
            continue
        origin, _ = before[key][0]
        destination, line = after[key][0]
        if origin == destination:
            continue
        # A historical misplaced record can be repaired in order if the
        # destination uniquely spells this exact qualified source name.
        if destination >= 0 and records[destination] == key[0] and record_counts[key[0]] == 1:
            continue
        yield Finding(edit.path, line, 'G2',
                      f'The generated FUNCTION annotation for {key[0]} moved relative to the body.',
                      'Keep the original annotation above this body, or reattach it to its uniquely named record.')


def marker_owner(text):
    symbol = re.search(r'\bname=(\S+)', text)
    if symbol is None:
        return None
    name = symbol[1]
    if not name.startswith('?'):
        simple = re.fullmatch(r'[_@]?([A-Za-z_]\w*?)(?:@\d+)?', name)
        return simple[1] if simple else None
    kind = name[:3]
    special = kind in ('??0', '??1')
    if name.startswith('??') and not special:
        return None
    if '@@' not in name:
        return None
    parts = name[3 if special else 1:].split('@@', 1)[0].split('@')
    if not all(part.isidentifier() for part in parts):
        return None
    if special:
        parts.insert(0, ('~' if kind == '??1' else '') + parts[0])
    return '::'.join(reversed(parts))


ASM = {'asm', '__asm', '_asm', '__asm__'}
EMIT = {'_emit', '__emit', '__emit__'}
DECO = {'__declspec', '_declspec', '__attribute', '__attribute__'}
DECORATORS = DECO | {'__pragma', '_Pragma'}
CONTROL_STARTS = ASM | EMIT | DECORATORS | {'['}
PRAGMA = {'optimize', 'optimization_level', 'optimize_for', 'GCC', 'clang'}
ALIAS = {'__alias', '__alias__', 'alias', 'weakref', '__weakref__', 'selectany', '__selectany__'}
INHERITANCE = frozenset(prefix + kind + '_inheritance' for prefix in ('_', '__')
                        for kind in ('single', 'multiple', 'virtual'))
# MSVC keywords that steer code generation or name lookup. The tree has none of them.
KEYWORD_SPELLINGS = frozenset({'_assume', '__assume', '_forceinline', '__if_exists', '__if_not_exists',
                               '__identifier'}) | INHERITANCE
# A macro with one of these names rewrites every __declspec or #pragma operand that spells it.
DECLSPEC_SPECIFIER_NAMES = frozenset({
    'naked', 'noinline', 'dllexport', 'dllimport', 'selectany', 'align', 'allocate', 'novtable', 'nothrow',
    'thread', 'deprecated', 'uuid', 'noreturn', 'property', 'restrict', 'noalias', 'safebuffers', 'appdomain',
    'process',
})
PRAGMA_MACRO_NAMES = frozenset({
    'optimize', 'comment', 'inline_depth', 'inline_recursion', 'auto_inline', 'code_seg', 'data_seg', 'bss_seg',
    'const_seg', 'section', 'init_seg', 'intrinsic', 'function', 'check_stack', 'pointers_to_members', 'vtordisp',
    'runtime_checks', 'strict_gs_check', 'fenv_access', 'float_control', 'fp_contract', 'once', 'pack', 'warning',
    'pragma',
})
BANNED_MACRO_NAMES = DECLSPEC_SPECIFIER_NAMES | PRAGMA_MACRO_NAMES
# New __declspec operands. A uuid takes exactly one string literal; noreturn takes none.
ALLOWED_DECLSPEC = frozenset({'noreturn', 'uuid'})

SDK_TABLE = Path(__file__).with_name('sdk_control_macros.json')
SDK_SCHEMA = 'bfme2-sdk-control-macros/1'
SDK_KEYS = ('control_keyword_macros', 'force_inline_macros', 'paste_stringize_macros', 'sdk_delimiter_macros')


def load_sdk_macros(path=SDK_TABLE):
    """The generated SDK macro table. gen_sdk_control_macros.py documents its three parts."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(data, dict) or data.get('schema') != SDK_SCHEMA or any(
            not isinstance(data.get(key), list)
            or not all(isinstance(name, str) and IDENT.fullmatch(name) for name in data[key])
            for key in SDK_KEYS):
        raise ValueError('The trusted SDK macro table is invalid.')
    return {key: frozenset(data[key]) for key in SDK_KEYS}


SDK_MACROS = load_sdk_macros()
SDK_CONTROL_MACROS = SDK_MACROS['control_keyword_macros']
SDK_FORCE_INLINE_MACROS = SDK_MACROS['force_inline_macros']
SDK_PASTE_MACROS = SDK_MACROS['paste_stringize_macros']
SDK_DELIMITER_MACROS = SDK_MACROS['sdk_delimiter_macros']
ALL_SDK_CONTROL_MACROS = SDK_CONTROL_MACROS | SDK_FORCE_INLINE_MACROS | SDK_PASTE_MACROS
# Parts (i) and (ii) spell a control, a linkage or a pasted name wherever they are expanded.
SDK_BARE_MACROS = SDK_CONTROL_MACROS | SDK_PASTE_MACROS


def pragma_kind(values, policy, path):
    directive = values[0] if values else ''
    if directive in policy.allowed_pragmas['all'] or directive in policy.allowed_pragmas.get(
        policy.kind(path), ()
    ):
        return None
    if directive in ('weak', 'redefine_extname', 'alias'):
        return 'symbol alias pragma'
    if directive == 'comment' and any(word in ('linker', 'lib') for word in values[1:4]):
        return 'linker pragma'
    if directive in PRAGMA and (directive not in ('GCC', 'clang') or any(
        word in ('optimize', 'optimize_for', 'optimization_level') for word in values[1:3]
    )):
        return 'optimization pragma'
    return 'compiler pragma' if not directive else f'compiler pragma {directive}'


PASTED_CONTROLS = tuple(sorted(ASM | EMIT | DECO | ALIAS | KEYWORD_SPELLINGS | BANNED_MACRO_NAMES
                               | ALL_SDK_CONTROL_MACROS | {
    "extern", "naked", "__naked__", "__pragma", "_Pragma", "noinline", "__noinline",
    "__noinline__", "__assume", "__forceinline", "WWINLINE",
}))


def paste_can_form(parts, parameters, names):
    """Match literal pieces and possible macro argument spellings in bounded time."""
    for name in names:
        offsets = {0}
        for part in parts:
            if part in parameters:
                # A preprocessing argument may also be empty.
                offsets = set(range(min(offsets), len(name) + 1))
            else:
                offsets = {at + len(part) for at in offsets if name.startswith(part, at)}
            if not offsets:
                break
        if len(name) in offsets:
            return True
    return False


def unsafe_paste(source, start, end):
    """Decide whether any direct paste or argument can form a protected control."""
    values = source.ordered
    if values[start + 1:start + 2] != ("define",) or end < start + 4:
        return False
    replacement = start + 3
    parameters = set()
    if (values[replacement:replacement + 1] == ("(",)
            and source.tokens[replacement - 1].stop == source.tokens[replacement].offset):
        close = matching(values, replacement)
        if close is None or close >= end:
            return "##" in values[replacement:end]
        parameters.update(word for word in values[replacement + 1:close] if word.isidentifier())
        if "..." in values[replacement + 1:close]:
            parameters.add("__VA_ARGS__")
        replacement = close + 1
    cursor = replacement
    while cursor < end:
        if values[cursor] != "##":
            cursor += 1
            continue
        if cursor == replacement:
            return True
        parts = [values[cursor - 1]]
        while cursor < end and values[cursor] == "##":
            if cursor + 1 == end or values[cursor + 1] == "##":
                return True
            parts.append(values[cursor + 1])
            cursor += 2
        if paste_can_form(parts, parameters, PASTED_CONTROLS):
            return True
    return False


# Workarounds for the C runtime, the SDK and STLport. The original was built
# from the stock headers with one setting per library, so a source file never
# needs to declare a runtime function, reach an import slot or reconfigure a
# library header itself.
LIBRARY_MACRO = re.compile(r'_CRTIMP\w*|_BFME_\w+|_STLP_BFME_\w+|BFME_PARTICLE_LIST_NODE_TAIL'
                           r'|BFME_HASHTABLE_NEW_NODE_NOFORCEINLINE|_DLL|_MT|_STL|__STL_\w*|_INC_\w+'
                           r'|dllimport|DECLSPEC_IMPORT'
                           r'|WIN(?:BASE|USER|GDI|ADV|MM|OLE|SHELL)API')
# STLport settings are refused in source files only. A shared header may hold the
# library-wide setting, as Zero Hour's PreRTS.h does with _STLP_USE_NEWALLOC.
SOURCE_ONLY_MACRO = re.compile(r'_STLP_\w+')
IMPORT_MACROS = {'_CRTIMP', 'DECLSPEC_IMPORT', 'WINBASEAPI', 'WINUSERAPI', 'WINGDIAPI', 'WINADVAPI',
                 'WINMMAPI', 'WINOLEAPI', 'WINSHELLAPI', 'WINSOCK_API_LINKAGE'}
DECLSPEC = {'__declspec', '_declspec'}
CALLING = {'__cdecl', '_cdecl', 'cdecl', '__stdcall', '_stdcall', 'WINAPI', 'APIENTRY', 'CALLBACK',
           '__fastcall', 'PASCAL', 'WSAAPI', 'STDAPICALLTYPE'} | IMPORT_MACROS
NOT_DECLARATOR = {'return', 'else', 'do', 'case', 'throw', 'new', 'delete', 'sizeof', 'goto'}
REPEATABLE = {'assert.h', 'cassert'}


def linkage_blocks(values):
    """Per token: true inside an `extern "C" { ... }` block."""
    stack, flags = [], []
    active = 0
    for i, value in enumerate(values):
        flags.append(active > 0)
        if value == '{':
            stack.append(i > 1 and values[i-1].startswith('"') and values[i-2] == 'extern')
            active += stack[-1]
        elif value == '}' and stack:
            active -= stack.pop()
    return flags


def statement_start(values, i):
    while i > 0 and values[i-1] not in (';', '{', '}'):
        i -= 1
    return i


def condition_frames(source):
    """Yield (directive start, end, branch path, inside #if 0) for each directive."""
    values = source.ordered
    stack, serial = [], 0
    for start, end in source.directives():
        word = values[start+1] if start + 1 < end else ''
        if word in ('if', 'ifdef', 'ifndef'):
            serial += 1
            stack.append((serial, 0, values[start+1:end] == ('if', '0')))
        elif word in ('elif', 'else') and stack:
            serial_id, branch, _ = stack[-1]
            stack[-1] = (serial_id, branch + 1, False)
        elif word == 'endif' and stack:
            stack.pop()
        yield start, end, tuple(x[:2] for x in stack), any(x[2] for x in stack)


def include_spelling(values):
    """The header an include names, the same for "..." and <...>."""
    if len(values) == 1 and values[0].startswith('"') and values[0].endswith('"'):
        name = values[0][1:-1]
    elif len(values) > 2 and values[0] == '<' and values[-1] == '>':
        name = ''.join(values[1:-1])
    else:
        return None
    return name.replace('\\', '/').lower()


UNBALANCED_ATTRIBUTE = 'unbalanced compiler attribute'


def attribute_close(values, opening, owner=None):
    """The closing parenthesis of an attribute operand, or None when it is unmatched or a directive cuts it."""
    close = matching(values, opening)
    if close is None:
        return None
    if owner is not None and any(owner[k] != owner[opening - 1] for k in range(opening, close + 1)):
        return None
    return close


def import_at(values, i, end, owner=None):
    """An import declaration or import-slot name starting at values[i], before `end`.

    An attribute operand that is unmatched, runs past `end` or holds a preprocessor
    directive is reported as such: its operand cannot be read, so it is never accepted.
    """
    value = values[i]
    if value.startswith(('__imp_', '_imp__')) and value.isidentifier():
        return i, i + 1, 'import table reference'
    if value in IMPORT_MACROS:
        return i, i + 1, 'hand-written import declaration'
    if value in DECLSPEC and values[i+1:i+2] == ('(',):
        close = attribute_close(values, i + 1, owner)
        if close is None or close >= end:
            return i, min(i + 2, end), UNBALANCED_ATTRIBUTE
        args = values[i+2:close]
        if 'dllimport' in args:
            return i, close + 1, 'hand-written import declaration'
        if 'nothrow' in args:
            return i, close + 1, 'nothrow declaration'
    return None


def real_import(values, i, end, owner=None):
    found = import_at(values, i, end, owner)
    return found if found and found[2] != UNBALANCED_ATTRIBUTE else None


def without_declspecs(values):
    out, i = [], 0
    while i < len(values):
        if values[i] in DECLSPEC and values[i+1:i+2] == ('(',):
            close = matching(values, i+1)
            if close is not None:
                i = close + 1
                continue
        out.append(values[i])
        i += 1
    return out


def workaround_spans(source, policy, path):
    """Yield (token start, end, kind) for runtime, SDK and library workarounds."""
    if path.startswith(policy.vendored) and '/shims/' not in path:
        return
    is_source = policy.kind(path) == 'source'
    values = source.ordered
    includes = defaultdict(list)
    previous = ()
    directive_tokens = set()
    owner = [-1] * len(values)
    for start, end, frame, dead in condition_frames(source):
        directive_tokens.update(range(start, end))
        owner[start:end] = [start] * (end - start)
        words = values[start+1:end]
        word = words[0] if words else ''
        if word in ('define', 'undef') and len(words) > 1:
            name = words[1]
            # Only a header has an include guard. A source file reconfigures the library it includes.
            guard = (not is_source and word == 'define' and len(words) == 2
                     and previous == ('ifndef', name))
            if not guard and (LIBRARY_MACRO.fullmatch(name)
                              or (is_source and SOURCE_ONLY_MACRO.fullmatch(name))):
                yield start, end, 'library configuration macro'
            elif is_source and name in policy.runtime_names:
                yield start, end, 'runtime function macro'
            else:
                # A macro body can spell an import as well as a declaration can.
                for i in range(start + 3, end):
                    found = import_at(values, i, end)
                    if found:
                        yield found
        elif word == 'include' and not dead:
            spelling = include_spelling(words[1:])
            if (spelling and spelling.endswith(('.h', '.hpp', '.hh'))
                    and spelling.rsplit('/', 1)[-1] not in REPEATABLE):
                includes[spelling].append((start, end, frame))
        previous = tuple(words[:2])
    # Every copy of a header included twice on one branch path is reported, so the
    # copy a change adds is refused wherever it is placed.
    for sites in includes.values():
        for start, end, frame in sites:
            if any(other is not start and (frame[:len(path_)] == path_ or path_[:len(frame)] == frame)
                   for other, _, path_ in sites):
                yield start, end, 'repeated include'

    names = policy.runtime_names | policy.platform_names
    # Linkage flags are read only for a runtime or SDK name, and only an
    # `extern "C" {` block can set one.
    has_names = not names.isdisjoint(values)
    in_linkage = linkage_blocks(values) if has_names and 'extern' in values else None
    import_triggers = IMPORT_MACROS | DECLSPEC
    token_count = len(values)
    for i, value in enumerate(values):
        if i in directive_tokens:
            continue
        if value in import_triggers or (value[0] == '_' and value.startswith(('__imp_', '_imp__'))):
            found = import_at(values, i, token_count, owner)
            if found:
                yield found
                continue
        if value not in names or values[i+1:i+2] != ('(',):
            continue
        close = matching(values, i+1)
        after = values[close+1:close+2] if close is not None else ()
        if after not in ((';',), ('throw',), ('{',)):
            continue
        head = without_declspecs(values[statement_start(values, i):i])
        before = values[i-1] if i else ''
        declarator = before in CALLING or before in ('*', '&') or (
            before.isidentifier() and before not in NOT_DECLARATOR)
        # A runtime or SDK name is only taken as a hand declaration when the
        # statement also asks for C linkage, a calling convention or an import.
        marked = (in_linkage and in_linkage[i]) or 'extern' in head or any(x in CALLING for x in head)
        if declarator and marked and '=' not in head and '(' not in head:
            # A local body cannot be the imported function of the same name.
            yield i, close + 1, ('local body with a runtime name' if after == ('{',)
                                 else 'runtime function declaration')


CPLUSPLUS_GUARDS = {('ifdef', '__cplusplus'), ('if', 'defined', '__cplusplus'),
                    ('if', 'defined', '(', '__cplusplus', ')')}
CONDITIONALS = {'if', 'ifdef', 'ifndef'}
# The two arms of a header's `#ifdef __cplusplus` linkage guard.
GUARD_ARMS = {('extern', '"C"', '{'), ('}',)}
LINKAGE_STOPS = {';', '{', '(', '=', ',', '['}
CV_SUFFIX = {'const', 'volatile'}
TYPE_HEADS = {'struct', 'class', 'union', 'enum'}
# A calling convention spelled by a macro (GCALL -> __stdcall) cannot change linkage.
PLAIN_CALLING = CALLING - IMPORT_MACROS
STRING_LITERAL = re.compile(r'(?:u8|[LuU])?"((?:\\.|[^"\\])*)"', re.S)
ESCAPE = re.compile(r'\\(?:([0-7]{1,3})|x([0-9A-Fa-f]+)|(.))', re.S)
SIMPLE_ESCAPES = {'a': '\a', 'b': '\b', 'f': '\f', 'n': '\n', 'r': '\r', 't': '\t', 'v': '\v'}


def literal_text(value):
    """The characters of one string literal token after escape processing, or None."""
    literal = STRING_LITERAL.fullmatch(value)
    if literal is None:
        return None

    def escape(match):
        if match[1]:
            return chr(int(match[1], 8))
        if match[2]:
            return chr(int(match[2][-8:], 16) % 0x110000)
        return SIMPLE_ESCAPES.get(match[3], match[3])
    return ESCAPE.sub(escape, literal[1])


def literal_runs(values, start, end):
    """Each run of adjacent string literals in values[start:end] as one concatenated string (phase 6)."""
    run = None
    for i in range(start, end):
        text = literal_text(values[i])
        if text is None:
            if run is not None:
                yield run
            run = None
        else:
            run = (run or '') + text
    if run is not None:
        yield run


def replacement_start(source, start, end):
    """The first replacement-list token of the #define at directive interval [start, end)."""
    values, tokens = source.ordered, source.tokens
    body = start + 3
    if (body < end and values[body] == '(' and tokens[body - 1].stop == tokens[body].offset):
        close = matching(values, body)
        return end if close is None or close >= end else close + 1
    return body


def defined_macros(*sources):
    """{name: {(function_like, replacement value tuple)}} for every #define in SOURCES."""
    macros = defaultdict(set)
    for source in sources:
        values, tokens = source.ordered, source.tokens
        for start, end in source.directives():
            if end - start > 2 and values[start + 1] == 'define':
                body = start + 3
                func_like = (body < end and values[body] == '('
                             and tokens[body - 1].stop == tokens[body].offset)
                macros[values[start + 2]].add(
                    (func_like, values[replacement_start(source, start, end):end]))
    return dict(macros)


def inert_macro(bodies):
    """True when every definition is object-like and empty or one plain calling convention."""
    return all(not func_like and (not body or (len(body) == 1 and body[0] in PLAIN_CALLING))
               for func_like, body in bodies)


def calling_macro(bodies):
    return all(not func_like and len(body) == 1 and body[0] in PLAIN_CALLING
               for func_like, body in bodies)


def declared_types(source):
    """Type names a source declares: class, struct, union and enum tags and typedef names."""
    values = source.ordered
    hidden = {i for start, end in source.directives() for i in range(start, end)}
    names = set()
    count = len(values)
    for i, value in enumerate(values):
        if i in hidden:
            continue
        if value in TYPE_HEADS and i + 1 < count and IDENT.fullmatch(values[i + 1]):
            names.add(values[i + 1])
        elif value == 'typedef':
            depth, j = 0, i + 1
            while j < count and not (values[j] == ';' and depth == 0):
                current = values[j]
                if current in ('(', '[', '{'):
                    depth += 1
                elif current in (')', ']', '}'):
                    depth -= 1
                elif IDENT.fullmatch(current) and current not in NOT_NAMES and j + 1 < count:
                    following, before = values[j + 1], values[j - 1]
                    if ((following in (',', ';', '[') and depth == 0)
                            or (following == ')' and (before in ('*', '&') or before in CALLING))):
                        names.add(current)
                j += 1
    return names


def directive_owner(source):
    """Per token: the start of the directive holding it, else -1."""
    owner = [-1] * len(source.tokens)
    for start, end in source.directives():
        owner[start:end] = [start] * (end - start)
    return owner


def unbalanced_arms(source, hidden):
    """[start, end) token intervals of conditional arms whose own { and } tokens do not balance.

    The compiler keeps one arm and the lexer reads all of them, so braces that only
    balance across arms place a body or a linkage block differently for each reader.
    """
    values = source.ordered
    arms, stack = [], []
    for start, end in source.directives():
        word = values[start + 1] if start + 1 < end else ''
        if word in CONDITIONALS:
            stack.append((values[start + 1:end], end))
        elif word in ('elif', 'else', 'endif') and stack:
            opening, arm = stack.pop()
            arms.append((opening, arm, start))
            if word != 'endif':
                stack.append((values[start + 1:end], end))
    arms.extend((opening, arm, len(values)) for opening, arm in stack)
    found = []
    for opening, start, end in arms:
        kept = tuple(values[k] for k in range(start, end) if k not in hidden)
        if kept.count('{') != kept.count('}') and not (opening in CPLUSPLUS_GUARDS and kept in GUARD_ARMS):
            found.append((start, end))
    return found


def next_kept(values, index, stop, skip, step):
    index += step
    while 0 <= index < stop and index in skip:
        index += step
    return index if 0 <= index < stop else None


def ends_statement(values, start, open_brace, close, stop, skip):
    """True when the braces at [open_brace, close] are a function body, which ends its statement.

    A brace after `=` (an initializer) or after a class head runs on to its `;`, and so
    does any brace followed by `,`, `;` or `=`.
    """
    before = next_kept(values, open_brace, stop, skip, -1)
    if before is None or before < start or values[before] == '=':
        return False
    depth = 0
    for k in range(start, open_brace):
        if k in skip:
            continue
        if values[k] in ('(', '['):
            depth += 1
        elif values[k] in (')', ']'):
            depth -= 1
        elif depth == 0 and values[k] in TYPE_HEADS:
            return False
    after = next_kept(values, close, stop, skip, 1)
    if after is not None and values[after] in (',', ';', '='):
        return False
    return values[before] in (')', 'const', 'volatile')


def linkage_statements(values, start, stop, skip):
    """Yield (start, end, kept token indices, complete) for the statements in values[start:stop].

    Directive tokens in SKIP are left out of a statement rather than ending it. A brace
    group that does not close before STOP makes the rest one incomplete statement.
    """
    i = start
    while i < stop:
        if i in skip or values[i] == ';':
            i += 1
            continue
        j, kept = i, []
        while j < stop and values[j] != ';':
            if j in skip:
                j += 1
                continue
            kept.append(j)
            if values[j] == '{':
                open_brace = j
                close = matching(values, open_brace)
                if close is None or close >= stop:
                    kept.extend(k for k in range(open_brace + 1, stop) if k not in skip)
                    yield i, stop, kept, False
                    return
                kept.extend(k for k in range(open_brace + 1, close + 1) if k not in skip)
                j = close
                if ends_statement(values, i, open_brace, close, stop, skip):
                    break
            j += 1
        if j < stop and values[j] == ';':
            kept.append(j)
        yield i, min(j + 1, stop), kept, True
        i = j + 1


def opening_of(values, close):
    """The index of the group opening that values[close] closes, scanning backwards."""
    pairs = {')': '(', ']': '[', '}': '{'}
    stack = []
    for k in range(close, -1, -1):
        value = values[k]
        if value in pairs:
            stack.append(pairs[value])
        elif value in ('(', '[', '{'):
            if not stack or stack.pop() != value:
                return None
            if not stack:
                return k
    return None


_DECLARATOR_QUALIFIERS = frozenset({
    'const', 'volatile', 'extern', 'static', 'inline', '__inline', '__forceinline',
    'virtual', 'explicit', 'mutable', 'register', 'auto',
})


def declarator_name(head):
    """The one name a declarator head declares, unwrapping parenthesized declarators, else None."""
    head = without_declspecs(head)
    while head:
        if head[-1] in CV_SUFFIX:
            head.pop()
            continue
        if head[-1] == ')':
            opening = opening_of(head, len(head) - 1)
            if opening is None:
                return None
            if opening and head[opening - 1] == 'throw':
                del head[opening - 1:]
                continue
        break
    while head and head[-1] == ']':
        opening = opening_of(head, len(head) - 1)
        if opening is None:
            return None
        del head[opening:]
    if not head:
        return None
    if head[-1] == ')':
        opening = opening_of(head, len(head) - 1)
        if opening is None:
            return None
        prefix = head[:opening]
        if prefix and prefix[-1] == ')':
            # (declarator)(parameters): unwrap the parenthesized declarator directly.
            p_open = opening_of(prefix, len(prefix) - 1)
            if p_open is None:
                return None
            return declarator_name(prefix[p_open + 1:-1])
        if (prefix and IDENT.fullmatch(prefix[-1]) and prefix[-1] not in NOT_NAMES
                and prefix[-1] not in CALLING
                and not (len(prefix) >= 2 and prefix[-2] == '::')
                and any(tok not in _DECLARATOR_QUALIFIERS and tok not in CALLING for tok in prefix[:-1])):
            return prefix[-1]
        # A parenthesized declarator: (name), (*name), (__cdecl name(params)).
        return declarator_name(head[opening + 1:-1])
    if '(' in head:
        # A name after a parameter list, or a group a plain declarator cannot hold.
        return None
    name = head[-1]
    return name if IDENT.fullmatch(name) and name not in NOT_NAMES and name not in CALLING else None


def single_declared_name(body):
    """The single name one statement declares or defines, else None (refused).

    None for a top-level comma, unbalanced groups, a brace group followed by more
    than `;`, or a declarator that is not one plain or parenthesized name.
    """
    values = list(body)
    while values and values[-1] == ';':
        values.pop()
    if not values:
        return None
    depth, first_brace, assign = 0, None, None
    for k, value in enumerate(values):
        if value in ('(', '[', '{'):
            if value == '{' and depth == 0 and first_brace is None:
                first_brace = k
            depth += 1
        elif value in (')', ']', '}'):
            depth -= 1
            if depth < 0:
                return None
        elif depth == 0 and value == ',':
            return None
        elif depth == 0 and value == '=' and assign is None and first_brace is None:
            assign = k
    if depth:
        return None
    if first_brace is not None and matching(values, first_brace) != len(values) - 1:
        return None
    stop = min(k for k in (assign, first_brace, len(values)) if k is not None)
    return declarator_name(values[:stop])


def _has_bare_literal(tokens, values, indices):
    """True when INDICES contains a string literal not acting as a default-argument value after `=`."""
    prev = None
    for k in indices:
        if tokens[k].kind == 'literal' and prev != '=':
            return True
        prev = values[k]
    return False


def linkage_heads(source, skip, triggers, macros=None):
    """Yield (extern index, first body index, delimiter index, block) for linkage specifications.

    A string literal of any spelling between `extern` and the first `;`, `{`, `(`,
    `=` or `,` is a linkage name, as are `extern NAME {`, `extern MACRO` for a
    macro in TRIGGERS, and `extern [prefix] MACRO(...)` calls that wrap a linkage
    literal or precede a declaration/block. Only an exact "C++" asks for C++ linkage.
    """
    values, tokens = source.ordered, source.tokens
    count = len(values)
    macros = macros or {}
    for i, value in enumerate(values):
        if value != 'extern' or i in skip:
            continue
        j, seen = i + 1, []
        while j < count:
            if j in skip:
                j += 1
                continue
            if values[j] == '(' and seen and values[seen[-1]] in DECLSPEC:
                close = matching(values, j)
                if close is None:
                    break
                seen.pop()
                j = close + 1
                continue
            if values[j] in LINKAGE_STOPS:
                break
            seen.append(j)
            j += 1
        literals = [k for k in seen if tokens[k].kind == 'literal']
        effective = [k for k in seen if not (values[k] in macros and inert_macro(macros[values[k]]))]
        trigger_at = next((k for k in effective if values[k] in triggers), None)
        if literals:
            if [values[k] for k in literals] == ['"C++"'] and seen[0] == literals[0]:
                continue
            body = literals[-1] + 1
            delimiter = j
        elif trigger_at is not None:
            if j < count and values[j] == '(' and trigger_at == seen[-1] and values[trigger_at] not in DECLSPEC:
                close = matching(values, j)
                body = close + 1 if close is not None else trigger_at + 1
                after = next_kept(values, close, count, skip, 1) if close is not None else None
                delimiter = after if after is not None else count
            else:
                body = trigger_at + 1
                delimiter = j
        elif (seen and j < count and values[j] == '('
              and IDENT.fullmatch(values[seen[-1]]) and values[seen[-1]] not in NOT_NAMES
              and values[seen[-1]] not in DECLSPEC):
            close = matching(values, j)
            inner = [k for k in range(j + 1, close) if k not in skip] if close is not None else []
            after = next_kept(values, close, count, skip, 1) if close is not None else None
            # Reject function-like macro wrappers around a linkage literal or trigger, e.g.
            # extern _STLP_SIMPLE_TYPE("C") void f() {} or extern IN _MESG("C") { ... }.
            suspicious_call = (
                close is None
                or values[seen[-1]] in triggers
                or _has_bare_literal(tokens, values, inner)
                or any(values[k] in triggers for k in inner)
                or (after is not None and values[after] not in ('(', '[', ';', ',', '=', '{', 'const', 'volatile', 'throw'))
                or (len(effective) == 1 and after is not None and values[after] == '{')
            )
            if not suspicious_call:
                continue
            body = close + 1 if close is not None else seen[0] + 1
            delimiter = after if after is not None else count
        elif (j < count and values[j] == '{' and (len(seen) == 1 or len(effective) == 1)
              and IDENT.fullmatch(values[(effective or seen)[0]])
              and values[(effective or seen)[0]] not in NOT_NAMES):
            body = (effective or seen)[0] + 1
            delimiter = j
        else:
            continue
        block = delimiter < count and values[delimiter] == '{' and not any(k >= body for k in seen)
        yield i, body, delimiter, block


def c_linkage_spans(source, policy, path, c_names=frozenset(), *, macros=None, types=frozenset(),
                    added=frozenset()):
    """Yield (token start, end) for C linkage given to code that is not C.

    Exempt are C files and vendored libraries, `extern "C"` wrapped only around
    #include lines (a C header), the unchanged `#ifdef __cplusplus` form of a header
    that C code includes too, typedefs, and declarations whose single name is a C
    name the base ledger places on a C object, a prebuilt library or an import, or a
    runtime or SDK function declaration (refused separately when hand-written).

    In that order, a statement is refused first when it holds `friend`, an SDK macro
    that can spell a statement delimiter, or a macro the change defines that is not
    one plain calling convention. A runtime or SDK name never exempts a body or an
    initializer, and a name the file declares as a type never exempts anything.
    Unreadable spans (an unmatched brace or a conditional arm with unbalanced braces)
    are refused whole.
    """
    if path.startswith(policy.vendored) or path.lower().endswith('.c') or not policy.kind(path):
        return
    values = source.ordered
    if 'extern' not in values:
        return
    macros = defined_macros(source) if macros is None else macros
    triggers = {name for name, bodies in macros.items() if not inert_macro(bodies)} | SDK_PASTE_MACROS
    directive_tokens, guarded = set(), {}
    is_header = policy.kind(path) == 'header'
    for start, end in source.directives():
        directive_tokens.update(range(start, end))
        if is_header and values[start+1:end] in CPLUSPLUS_GUARDS:
            guarded[end] = source.tokens[start].line
    heads = list(linkage_heads(source, directive_tokens, triggers, macros))
    if not heads:
        return
    local_types = declared_types(source) | set(types)
    arms = unbalanced_arms(source, directive_tokens)
    names = policy.runtime_names | policy.platform_names | c_names
    count = len(values)

    def refused(full, body, kept, end):
        if any(value == 'friend' or value in SDK_DELIMITER_MACROS
               or (value in macros and not calling_macro(macros[value])) for value in full):
            return True
        if body[:1] == ['typedef']:
            return False
        if any(real_import(values, k, end) for k in kept):
            return False
        name = single_declared_name(body)
        if name is None or name in local_types:
            return True
        return name not in (c_names if '{' in body else names)

    for i, body_start, delimiter, block in heads:
        existing_guard = i in guarded and guarded[i] not in added
        prefix = [values[k] for k in range(i, body_start) if k not in directive_tokens]
        has_trigger = any(values[k] in triggers for k in range(i, body_start) if k not in directive_tokens)
        if block:
            close = matching(values, delimiter)
            end = count if close is None else close + 1
            spans = None if close is None else list(linkage_statements(values, delimiter + 1, close,
                                                                       directive_tokens))
            if not has_trigger:
                prefix = []
        else:
            spans = list(linkage_statements(values, body_start, count, directive_tokens))[:1]
            end = spans[0][1] if spans else body_start
        if spans is None or (not spans and has_trigger) or any(start < end and stop > i for start, stop in arms):
            if not existing_guard or any(
                    n in added for n in range(source.tokens[i].line, source.tokens[min(end, count) - 1].end_line + 1)):
                yield i, max(end, i + 1)
            continue
        for start, stop, kept, complete in spans:
            if existing_guard and not any(
                    n in added for n in range(source.tokens[start].line, source.tokens[stop - 1].end_line + 1)):
                continue
            body = [values[k] for k in kept]
            if not complete or refused(prefix + body, body, kept, stop):
                yield (i if prefix else start), stop


FOREIGN_COMPILERS = frozenset({
    '__GNUC__', '__GNUG__', '__clang__', '__llvm__', '__INTEL_COMPILER', '__ICC', '__ICL', '__ECC',
    '__BORLANDC__', '__CODEGEARC__', '__TURBOC__', '__WATCOMC__', '__MWERKS__', '__SUNPRO_C', '__SUNPRO_CC',
    '__IBMC__', '__IBMCPP__', '__xlC__', '__xlc__', '__HP_aCC', '__HP_cc', '__DMC__', '__SC__', '__ZTC__',
    '__EDG__', '__COMO__', '__DECC', '__DECCXX', '__PGI', '__PATHCC__', '__TINYC__', '__PCC__', '__LCC__',
    '__MINGW32__', '__MINGW64__', '__CYGWIN__', '__CC_ARM', '__ARMCC_VERSION', '__NVCC__', '__CUDACC__',
    '__SDCC', '__KCC', '__DCC__', '__ghs__', '__IAR_SYSTEMS_ICC__', '__TI_COMPILER_VERSION__', '_CRAYC',
    '__HIGHC__', '__MRC__', '__APPLE_CC__', '__OPEN64__', '__NWCC__', '__DJGPP__', '__EMX__',
})
STANDARD_DIRECTIVES = {'if', 'ifdef', 'ifndef', 'elif', 'else', 'endif', 'define', 'undef', 'include',
                       'pragma', 'error', 'line'}
# rva*/m_unk0x* names behind a descriptive macro escape the address-name check.
ADDRESS_ALIAS = re.compile(r'(?:_?G?Rva|_?rva|RVA)_?(?:0[xX])?[0-9A-Fa-f]{6,8}\w*|m_unk0x[0-9A-Fa-f]+\w*')
APT_ASSERT = 'include/apt/assert.h'
APT_PREFIXES = ('src/Code/Libraries/Source/Apt/', 'include/Apt/')
# Apt units the ledger has not placed yet keep their assertion header until they move.
APT_UNPLACED = frozenset(f'src/unk/{name}.cpp' for name in (
    'G006D2D90', 'G006D3230', 'G006DBB20', 'G006DFDF0', 'G006E03A0', 'G006E6C00', 'O006D8A50', 'O006E01A0'))
# Draft stand-ins for SDK and STLport classes; the real library headers define them.
DRAFT_STAND_INS = ('include/draft/gdiplus/', 'include/draft/_stl/', 'include/draft/_sgi/')
SPACED_SPLICE = re.compile(r'(?:\\|\?\?/)[ \t]+$', re.M)
SPLIT_DIRECTIVE = 'directive spelled across a multi-line comment'


def apt_scope(path):
    return path.startswith(APT_PREFIXES) or path in APT_UNPLACED


def _logical_directives(source):
    """Directive token intervals after translation phase 3, where every comment is one space.

    A newline inside a block comment does not end a logical line, so `#/*\\n*/pragma`
    is one directive and `/*\\n*/ #pragma` at the start of a line is one too. Physical
    line numbers stay on the tokens. cpp.Source.directives() applies phase 3 itself.
    """
    return tuple(source.directives())


def _lexical_directives(source):
    """Directive token intervals split at every newline of the comment-masked code, block comments
    included: the physical-line reading a line-oriented reader would use. Where it disagrees with
    _logical_directives a directive is spelled across a multi-line comment."""
    tokens = source.tokens
    if not tokens:
        return ()
    code = source.code
    spans, start = [], 0
    for end in range(1, len(tokens)):
        if '\n' in code[tokens[end - 1].stop:tokens[end].offset]:
            if tokens[start].value == '#':
                spans.append((start, end))
            start = end
    if tokens[start].value == '#':
        spans.append((start, len(tokens)))
    return tuple(spans)


def declspec_specifiers(values, opening, close):
    """Yield (name, operand group or None) per top-level specifier in values[opening+1:close].

    A token that cannot start a specifier yields (None, None) and ends the walk.
    """
    i = opening + 1
    while i < close:
        value = values[i]
        if value == ',':
            i += 1
            continue
        if not IDENT.fullmatch(value):
            yield None, None
            return
        if i + 1 < close and values[i + 1] == '(':
            group = matching(values, i + 1)
            if group is None or group >= close:
                yield None, None
                return
            yield value, values[i + 1:group + 1]
            i = group + 1
        else:
            yield value, None
            i += 1


def declspec_allowed(specifiers, allowed):
    for name, group in specifiers:
        if name is None or name not in allowed:
            return False
        if name == 'uuid':
            if group is None or len(group) != 3 or STRING_LITERAL.fullmatch(group[1]) is None \
                    or not group[1].startswith('"'):
                return False
        elif group is not None:
            return False
    return True


def directive_kinds(source, start, end, policy, path, c_names):
    """Yield (start, end, kind) for preprocessor inputs a contributor cannot add to game code."""
    values = source.ordered
    words = values[start+1:end]
    word = words[0] if words else ''
    c_scope = (not path.startswith(policy.vendored) and not path.lower().endswith('.c')
               and policy.kind(path) is not None)
    if word and word not in STANDARD_DIRECTIVES:
        yield start, end, 'non-standard directive'
    elif word in ('define', 'undef') and len(words) > 1:
        name = words[1]
        if name in BANNED_MACRO_NAMES:
            yield start, end, 'macro named like a compiler control'
        if c_scope and name in c_names:
            yield start, end, 'macro named like a C ledger name'
        if word == 'define':
            body = replacement_start(source, start, end)
            if c_scope and ('extern' in values[body:end] or 'C' in literal_runs(values, body, end)):
                yield start, end, 'macro spelling a linkage specification'
            if any(source.tokens[k].kind == 'word' and ADDRESS_ALIAS.fullmatch(values[k]) for k in range(body, end)):
                yield start, end, 'address-shaped name behind a macro'
    elif word == 'include':
        spelling = include_spelling(words[1:])
        if spelling is None:
            yield start, end, 'computed include'
        else:
            quoted = words[1].startswith('"')
            targets = [t.casefold() for t in include_targets(path, spelling, quoted)]
            if APT_ASSERT in targets and not apt_scope(path):
                yield start, end, 'Apt assertion header outside Apt code'
            if any(t.startswith(DRAFT_STAND_INS) for t in targets):
                yield start, end, 'include of a Draft library stand-in'
    elif word in ('if', 'ifdef', 'ifndef', 'elif') and FOREIGN_COMPILERS.intersection(words[1:]):
        yield start, end, 'foreign compiler condition'


def forbidden(source, policy, path, c_names=frozenset(), *, macros=None, types=frozenset(), added=frozenset()):
    """Yield (physical start, end, construct kind, exact lexical fingerprint).

    MACROS maps each macro defined by any edited file on this side of the change to its
    replacement lists, and TYPES holds the type names those files declare. ADDED holds
    this side's added physical lines (a header's new `#ifdef __cplusplus` guard).
    """
    values = source.ordered
    count = len(values)

    def occurrence(start, end, kind):
        fingerprint = values[start:end]
        if kind in ('inline assembly', 'emitted bytes'):
            # A line break can delimit an instruction inside MS inline asm.
            # Spaces or comments around unchanged instructions are irrelevant.
            pairs = zip(source.tokens[start:end-1], source.tokens[start+1:end])
            line_breaks = tuple('\n' in source.code[a.stop:b.offset] for a, b in pairs)
            fingerprint = (fingerprint, line_breaks)
        payload = json.dumps(fingerprint, ensure_ascii=True, separators=(',', ':')).encode('ascii')
        signature = hashlib.sha256(payload).hexdigest()
        return source.tokens[start].line, source.tokens[end-1].end_line, kind, signature

    def physical(line, kind, text):
        payload = json.dumps([kind, text], ensure_ascii=True, separators=(',', ':')).encode('ascii')
        return line, line, kind, hashlib.sha256(payload).hexdigest()

    # Translation phases 1 and 2: a splice another reader may not join, and a
    # line comment that swallows the next physical line (C4010).
    for match in SPACED_SPLICE.finditer(source.text):
        line = source.text.count('\n', 0, match.start()) + 1
        yield physical(line, 'line splice followed by whitespace', source.lines[line-1].strip())
    for comment in source.comments:
        if comment.kind == 'line' and comment.end_line > comment.line:
            yield physical(comment.line, 'line comment continued onto the next line', comment.value)

    directives = _lexical_directives(source)
    logical = _logical_directives(source)
    owner = directive_owner(source)
    has_paste = '##' in values
    lexical_set, logical_set = set(directives), set(logical)
    for start, end in sorted(lexical_set | logical_set):
        if (start, end) not in lexical_set or (start, end) not in logical_set:
            yield occurrence(start, end, SPLIT_DIRECTIVE)
        if has_paste and unsafe_paste(source, start, end):
            yield occurrence(start, end, 'token pasting that can form a forbidden compiler control')
        if values[start+1:start+2] == ('pragma',):
            kind = pragma_kind(values[start+2:end], policy, path)
            if kind:
                yield occurrence(start, end, kind)
    for start, end in sorted(lexical_set | logical_set):
        for first, last, kind in directive_kinds(source, start, end, policy, path, c_names):
            yield occurrence(first, last, kind)

    define_params = {}
    for start, end in sorted(lexical_set | logical_set):
        if (end - start >= 4 and values[start + 1] == 'define' and values[start + 3] == '('
                and source.tokens[start + 2].stop == source.tokens[start + 3].offset):
            pclose = matching(values, start + 3)
            if pclose is not None and pclose < end:
                params = frozenset(
                    source.tokens[k].value for k in range(start + 4, pclose)
                    if source.tokens[k].kind == 'word'
                )
                if params:
                    for k in range(pclose + 1, end):
                        define_params[k] = params

    for i, value in enumerate(values):
        if value not in CONTROL_STARTS:
            continue
        following = values[i+1:i+2]
        if value in ASM or value in EMIT and not (i and values[i-1] in ASM):
            end = i + 1
            if following and following[0] in ('{', '('):
                close = matching(values, end)
                if close is not None:
                    end = close + 1
            elif end < count and following[0] not in (';', '}'):
                line = source.tokens[end-1].line
                while end < count and source.tokens[end].line == line and values[end] not in (';', '}'):
                    end += 1
            yield occurrence(i, end, 'inline assembly' if value in ASM else 'emitted bytes')
        elif value in DECORATORS:
            if following != ('(',):
                yield occurrence(i, i + 1, 'compiler attribute without an operand')
                continue
            close = attribute_close(values, i + 1, owner)
            if close is None:
                # An unmatched operand, or one a directive cuts, cannot be read: refuse it.
                yield occurrence(i, i + 2, UNBALANCED_ATTRIBUTE)
                continue
            args = values[i+2:close]
            enclosing = define_params.get(i)
            shadowed = bool(enclosing and any(
                (source.tokens[k].kind == 'word' and values[k] in enclosing) or values[k] == '##'
                for k in range(i + 2, close)
            ))
            kind = None
            if value == '__pragma':
                kind = 'macro-parameterized compiler pragma' if shadowed else pragma_kind(args, policy, path)
            elif value == '_Pragma':
                if len(args) == 1:
                    literal = re.fullmatch(r'(?:[LuU]|u8)?"(.*)"', args[0], re.S)
                    if literal:
                        decoded = re.sub(r'\\(["\\])', r'\1', literal[1])
                        kind = pragma_kind(Source(decoded, raw_strings=False).ordered, policy, path)
                if kind is None and (len(args) != 1 or not re.fullmatch(r'(?:[LuU]|u8)?".*"', args[0], re.S)):
                    kind = 'unrecognized compiler pragma'
            elif value in DECO:
                if 'naked' in args or '__naked__' in args:
                    kind = 'naked function'
                elif ALIAS.intersection(args):
                    kind = 'symbol alias'
            if kind:
                yield occurrence(i, close+1, kind)
            if value in DECLSPEC and (shadowed or not declspec_allowed(declspec_specifiers(values, i + 1, close),
                                                                       ALLOWED_DECLSPEC)):
                yield occurrence(i, close + 1, 'unapproved __declspec specifier')
        elif values[i:i+2] == ('[', '['):
            close = matching(values, i)
            if close is not None and ALIAS.intersection(values[i+2:close]):
                yield occurrence(i, close + 1, 'symbol alias')

    vendored = path.startswith(policy.vendored)
    apt = apt_scope(path)
    for i, token in enumerate(source.tokens):
        if token.kind != 'word':
            continue
        value = token.value
        if value in KEYWORD_SPELLINGS:
            yield occurrence(i, i + 1, 'compiler-specific keyword')
        elif value == 'APT_ASSERT_BREAK' and not apt:
            yield occurrence(i, i + 1, 'Apt assertion break outside Apt code')
        elif value in SDK_BARE_MACROS and not vendored and not (
                # File::TEXT names an enumerator. TEXT( or a macro naming TEXT expands the SDK macro.
                value == 'TEXT' and i and values[i-1] == '::' and values[i+1:i+2] != ('(',) and owner[i] < 0):
            yield occurrence(i, i + 1, 'SDK control macro')

    for start, end, kind in workaround_spans(source, policy, path):
        yield occurrence(start, end, kind)
    for start, end in c_linkage_spans(source, policy, path, c_names, macros=macros, types=types, added=added):
        yield occurrence(start, end, 'C linkage outside C code')


# Rules added after the original eight compare whole-file counts, so a moved or
# unchanged occurrence never counts as new.
NET_KINDS = frozenset({
    'line splice followed by whitespace', 'line comment continued onto the next line', SPLIT_DIRECTIVE,
    'non-standard directive', 'macro named like a compiler control', 'macro named like a C ledger name',
    'macro spelling a linkage specification', 'address-shaped name behind a macro', 'computed include',
    'Apt assertion header outside Apt code', 'include of a Draft library stand-in', 'foreign compiler condition',
    'compiler attribute without an operand', UNBALANCED_ATTRIBUTE, 'unapproved __declspec specifier',
    'compiler-specific keyword', 'Apt assertion break outside Apt code', 'SDK control macro',
})
NET_REMEDIES = {
    'SDK control macro': 'Write the declaration without SDK control or token-pasting macros. '
                         'Ask a maintainer about an existing approved exception.',
    'unapproved __declspec specifier': 'Use only __declspec(noreturn) or __declspec(uuid("...")). '
                                       'Ask a maintainer for a retail-matching specifier.',
    'Apt assertion header outside Apt code': 'Use the assertion header of this library, not Apt/Assert.h.',
    'Apt assertion break outside Apt code': 'Use the assertion macros of this library, not APT_ASSERT_BREAK.',
    'include of a Draft library stand-in': 'Include the real SDK or STLport header that defines this class.',
}


def net_findings(path, candidates, previous, added):
    """Report occurrences of a NET_KINDS construct beyond its count in the base file."""
    old = Counter((kind, key) for _, _, kind, key in previous if kind in NET_KINDS)
    grouped = defaultdict(list)
    for item in candidates:
        if item[2] in NET_KINDS:
            grouped[(item[2], item[3])].append(item)
    for identity, items in grouped.items():
        surplus = len(items) - old[identity]
        if surplus <= 0:
            continue
        items.sort(key=lambda item: (not any(n in added for n in range(item[0], item[1] + 1)), item[0]))
        for start, end, kind, _ in items[:surplus]:
            lines = [n for n in range(start, end + 1) if n in added]
            yield Finding(path, lines[0] if lines else start, 'G3', f'Added {kind}.',
                          NET_REMEDIES.get(kind, FORBIDDEN_FIX))


def needs_c_names(source):
    return any(word in source.ordered for word in ('extern', 'define', 'undef'))


def g3(ctx):
    """Refuse forbidden C/C++ constructs added by this change."""
    c_names = None
    olds = [edit.old for edit in ctx.edits.values()]
    news = [edit.new for edit in ctx.edits.values()]
    macros = defined_macros(*olds), defined_macros(*news)
    types = (set().union(*map(declared_types, olds)), set().union(*map(declared_types, news)))
    for edit in ctx.edits.values():
        if c_names is None and needs_c_names(edit.new) and ctx.policy.kind(edit.path):
            oid = ctx.repo.ledger_oid(ctx.base, optional=True)
            c_names = ctx.index.base_ledger(oid).c_linkage if oid else frozenset()
        names = c_names or frozenset()
        # Added lines matter to forbidden() only for a header's linkage guard.
        added = edit.added_lines() if '__cplusplus' in edit.new.ordered else None
        candidates = list(forbidden(edit.new, ctx.policy, edit.path, names, macros=macros[1], types=types[1],
                                    added=added or frozenset()))
        if not candidates:
            continue
        if added is None:
            added = edit.added_lines()
        previous = list(forbidden(edit.old, ctx.policy, edit.path, names, macros=macros[0], types=types[0]))
        yield from net_findings(edit.path, candidates, previous, added)
        candidates = [item for item in candidates if item[2] not in NET_KINDS]
        old = Counter(key for _, _, kind, key in previous if kind not in NET_KINDS)
        allowed = ctx.policy.approved.get(edit.path, Counter())
        unchanged = Counter()
        for start, end, _, key in candidates:
            if not any(n in added for n in range(start, end+1)):
                unchanged[key] += 1
        # Exact approved forms can remain in edited code, up to both the
        # maintainer cap and their original count. New copies cannot use it.
        remaining = (old & allowed) - unchanged
        for start, end, label, key in candidates:
            lines = [n for n in range(start, end+1) if n in added]
            if not lines:
                continue
            if remaining[key]:
                remaining[key] -= 1
                continue
            if old[key] and edit.old.ordered == edit.new.ordered:
                continue
            yield Finding(edit.path, lines[0], 'G3', f'Added {label}.',
                          C_LINKAGE_FIX if label == 'C linkage outside C code' else FORBIDDEN_FIX)


def stand_in_counts(source, path, index, base):
    """Discount only exact built-in void-pointer slots proved by a protected row."""
    kind = index.policy.kind(path)
    first_party = not path.startswith(index.policy.vendored)
    if kind == "header":
        claims = void_abi.header_candidates(source)
    else:
        claims = void_abi.candidates(source) if path.endswith(".cpp") else ()
    if not claims:
        return ratchets.counts(source, first_party=first_party)
    ledger = index.base_ledger(index.repo.ledger_oid(base))
    owned = ledger.unique_header_void_names if kind == "header" else ledger.void_abi_rows
    exempt = {offset for binding, spans in claims if binding in owned for offset in spans}
    return ratchets.counts(source, void_exempt=exempt, first_party=first_party)


def reference_owners(ctx, path):
    """Class names Zero Hour defines methods of in a reference source with the stem of PATH (Issue #2795 evidence)."""
    units = ctx.reference_units
    if units is None:
        units = defaultdict(list)
        for name, entry in ctx.repo.tree(ctx.base, 'reference'):
            if entry.regular and name.lower().endswith('.cpp'):
                units[ratchets.stem_key(name)].append(entry.oid)
        ctx.reference_units = units
    owners = set()
    for oid in units.get(ratchets.stem_key(path), ()):
        raw = ctx.repo.blob(oid, ctx.policy.limits['bytes_per_file'])[1]
        if raw is None:
            continue
        # Reference sources keep their original encodings; Latin-1 reads every byte.
        source = Source(raw.decode('latin-1').replace('\r\n', '\n'), raw_strings=False)
        owners.update(owner.rsplit('::', 1)[-1] for found, _ in ratchets.member_definitions(source) for owner in found)
    return owners


def foreign_method_lines(ctx):
    """foreign_method positions (Issue #2795) of each changed named unit, as {path: (old lines, new lines)}.

    Only definitions whose owner count changes are classified: an owner defined as often before as after adds
    nothing to the delta. The old side is read against the base tree; the new side also against the head
    version of every edited file, so a class or typedef the same change adds is known. Class typedefs are
    resolved first. The base tree is then searched only for owners not at home by their names, the unit's own
    types or Zero Hour evidence, and the ledger only for owners still foreign after that."""
    units = {}
    for edit in ctx.edits.values():
        if edit.path.startswith(ctx.policy.vendored) or not ratchets.named_unit(edit.path):
            continue
        members = [ratchets.member_definitions(source) for source in (edit.old, edit.new)]
        if ratchets.changed_owners(*members):
            units[edit.path] = edit
    if not units:
        return {}
    # Head facts of every edited file: its class typedefs and its types.
    head_aliases, head_types = {}, defaultdict(set)
    for edit in ctx.edits.values():
        for d in definitions(edit.new, aliases=True):
            if d.kind == 'alias':
                head_aliases[d.name] = d.target
            elif d.kind == 'type':
                head_types[d.name.split('<')[0]].add(edit.path)
    edited = set(ctx.edits)
    raw = {path: [ratchets.member_definitions(source) for source in (edit.old, edit.new)]
           for path, edit in units.items()}
    index = ctx.index
    index.move(ctx.base, aliases={name for sides in raw.values() for side in sides
                                  for name in ratchets.first_qualifiers(side)})
    base_aliases = {name: next(iter(paths.values())) for name, paths in index.aliases.items()
                    if len(set(paths.values())) == 1}
    new_aliases = {**{name: target for name, paths in index.aliases.items() for path, target in paths.items()
                      if path not in edited and len(set(paths.values())) == 1}, **head_aliases}

    pending, names = {}, set()
    for path, edit in units.items():
        members = [ratchets.member_definitions(source, aliases)
                   for source, aliases in ((edit.old, base_aliases), (edit.new, new_aliases))]
        changed = ratchets.changed_owners(*members)
        if not changed:
            continue
        evidence = reference_owners(ctx, path)
        pending[path] = sides = tuple(ratchets.unsettled_members(source, found, path, changed, evidence)
                                      for source, found in zip((edit.old, edit.new), members))
        names.update(owner for side in sides for owners, _ in side for owner in owners)
    if not names:
        return {}
    index = ctx.snapshot(sorted(names))

    def base_defined_in(name):
        return {path for internal in (False, True) for path in index.defs.get(('type', name, internal), ())}

    def head_defined_in(name):
        return (base_defined_in(name) - edited) | head_types.get(name, set())

    ledger = None

    def ledger_units(name):
        nonlocal ledger
        if ledger is None:
            oid = ctx.repo.ledger_oid(ctx.base, optional=True)
            ledger = index.ledger_class_units(oid) if oid else {}
        return ledger.get(name, {})

    def foreign(owners, path, defined_in):
        return (ratchets.defined_elsewhere(owners, path, defined_in)
                and not ratchets.ledger_homed(owners, path, ledger_units))

    return {path: tuple([line for owners, line in side if foreign(owners, path, defined_in)]
                        for side, defined_in in zip(sides, (base_defined_in, head_defined_in)))
            for path, sides in pending.items()}


SHARED_UNIT = ''


def move_units(ctx):
    """{path: unit} for the G4 deltas. Ordinary changed files share one unit, so code may move between them
    (G1 still refuses a // FUNCTION: body that moves to another file). A Draft header is its own unit: removing
    stand-ins from a Draft, or deleting a Draft outright, never pays for stand-ins added elsewhere. The one
    exception is an injective promotion (one Draft deleted and one permanent header added, each in exactly one
    pair), whose two files form one unit."""
    pairs, _ = promotion_pairs(ctx)
    olds = Counter(old for old, _ in pairs)
    news = Counter(new for _, new in pairs)
    units = {path: path if path.startswith(DRAFT) else SHARED_UNIT for path in ctx.edits}
    for old, new in pairs:
        if olds[old] == 1 and news[new] == 1:
            units[old] = units[new] = new
    return units


def enum_literal_lines(ctx):
    """{path: ((), lines)} of enum_literal_cast increases for each changed file whose casts of integer literals
    to named types changed. A cast counts only when its value names exactly one non-placeholder enumerator of
    the single, fully evaluated, non-sentinel definition of that enum in the head tree, and only when it takes
    that enumerator's place: the file gains such casts while spelling the enumerator fewer times. New code
    that writes a number the enum also names is reported by the G4c advisory instead (landed recoveries do it),
    and anything that cannot be decided is left to that advisory too."""
    sides, pending = {}, set()
    for edit in ctx.edits.values():
        if edit.path.startswith(ctx.policy.vendored) or not ctx.policy.kind(edit.path):
            continue
        old, new = (debt_inventory.enum_literal_casts(source) for source in (edit.old, edit.new))
        if Counter((name, value) for _, name, value in old) != Counter((name, value) for _, name, value in new):
            sides[edit.path] = old, new
            pending.update(name for _, name, _ in old + new)
    if not pending:
        return {}
    found = defaultdict(list)
    for edit in ctx.edits.values():
        if edit.new_exists and ctx.policy.kind(edit.path):
            for enum in debt_inventory.enums(edit.path, edit.new):
                for key in ({enum.name, enum.name.rsplit('::', 1)[-1]} & pending):
                    found[key].append(enum)
    index = ctx.snapshot(sorted(pending))
    limit = ctx.policy.limits['bytes_per_file']
    for name in sorted(pending):
        paths = {path for internal in (False, True) for path in index.defs.get(('type', name, internal), ())}
        for path in sorted(paths - set(ctx.edits)):
            entry = dict(ctx.repo.tree(ctx.base, path)).get(path)
            raw = ctx.repo.blob(entry.oid, limit)[1] if entry is not None and entry.regular else None
            if raw is None:
                continue
            try:
                source = Source(decode(raw), raw_strings=False)
            except UnicodeDecodeError:
                continue
            found[name].extend(enum for enum in debt_inventory.enums(path, source)
                               if name in (enum.name, enum.name.rsplit('::', 1)[-1]))
    verdicts = {}

    def enumerator(name, value):
        key = name, value
        if key not in verdicts:
            verdict, label = debt_inventory.resolve_enum_cast(found.get(name, []), value)
            verdicts[key] = label if verdict == 'fire' else None
        return verdicts[key]

    out = {}
    for path, (old, new) in sides.items():
        edit = ctx.edits[path]
        before = Counter(enumerator(name, value) for _, name, value in old)
        after = defaultdict(list)
        for line, name, value in new:
            label = enumerator(name, value)
            if label:
                after[label].append(line)
        words = [Counter(t.value for t in source.tokens if t.kind == 'word') for source in (edit.old, edit.new)]
        traded = []
        for label, lines in after.items():
            # A number that takes the place of its enumerator's name in this file: casts up, name uses down.
            count = min(len(lines) - before[label], words[0][label] - words[1][label])
            if count > 0:
                added = edit.added_lines()
                traded += ([n for n in lines if n in added] or lines)[:count]
        out[path] = [], sorted(traded)
    return out


def g4(ctx):
    """Report positive deltas of explicit stand-in patterns in each changed file (or injective promotion pair)."""
    units = move_units(ctx)
    totals = defaultdict(Counter)
    added = defaultdict(lambda: defaultdict(list))
    foreign = foreign_method_lines(ctx)
    enum_casts = enum_literal_lines(ctx)
    for edit in ctx.edits.values():
        old, new = (stand_in_counts(source, edit.path, ctx.index, ctx.base)
                    for source in (edit.old, edit.new))
        if edit.path in foreign:
            old['foreign_method'], new['foreign_method'] = foreign[edit.path]
        if edit.path in enum_casts:
            old['enum_literal_cast'], new['enum_literal_cast'] = enum_casts[edit.path]
        unit = units[edit.path]
        lines = edit.added_lines()
        for kind in ratchets.RULES:
            change = len(new[kind]) - len(old[kind])
            totals[unit][kind] += change
            if change > 0:
                hits = [n for n in new[kind] if n in lines] or new[kind]
                added[unit][kind].extend((edit.path, n) for n in hits[:change])
    for unit in sorted(totals):
        scope = ('changed files' if unit == SHARED_UNIT else 'this Draft header' if unit.startswith(DRAFT)
                 else 'this promoted header and its Draft')
        for kind in ratchets.RULES:
            delta = totals[unit][kind]
            if delta > 0:
                for path, line in added[unit][kind][:delta]:
                    yield Finding(path, line, 'G4', f'{kind.replace("_", " ")} increased by {delta} across {scope}.',
                                  ratchets.FIXES[kind])


def comment_lines(source, policy):
    generated = {line for line, _ in annotations(source, policy)}
    for token in source.comments:
        body = token.value[2:-2] if token.kind == 'block' and token.value.endswith('*/') else token.value[2:]
        for offset, text in enumerate(body.split('\n')):
            if token.line + offset not in generated:
                yield min(token.line + offset, token.end_line), text.strip()


def g5(ctx):
    """Check newly introduced comment text, independent of code on the same line."""
    for edit in ctx.edits.values():
        if edit.path.startswith(ctx.policy.vendored):
            continue
        old = list(comment_lines(edit.old, ctx.policy))
        new = list(comment_lines(edit.new, ctx.policy))
        if old == new:
            continue
        matcher = SequenceMatcher(None, [s for _, s in old], [s for _, s in new])
        for tag, _, _, start, stop in matcher.get_opcodes():
            if tag == 'equal':
                continue
            for line, text in new[start:stop]:
                for category, pattern in ctx.policy.comment.items():
                    # A trailing address next to a declaration is a concise
                    # evidence pointer. A free-standing row label just
                    # repeats the ownership metadata.
                    if category == 'bare address tag' and not (
                        edit.new.lines[line-1].lstrip().startswith(('//', '/*', '*'))
                    ):
                        continue
                    if pattern.search(text):
                        yield Finding(edit.path, line, 'G5', f'Added comment contains {category}.',
                                      'Explain the evidence or intent. Put reconstruction notes in the pull request description.')


def include_targets(path, spelling, quoted):
    spelling = spelling.replace('\\', '/')
    if quoted:
        yield posixpath.normpath(posixpath.join(posixpath.dirname(path), spelling))
    yield posixpath.normpath(posixpath.join('include', spelling))


def includes_path(path, spelling, quoted, candidates):
    return any(item in candidates for item in include_targets(path, spelling, quoted))


def primary_type(path, names):
    leaf_names = {name.rsplit('::', 1)[-1] for name in names}
    basename = PurePosixPath(path).stem
    if basename in leaf_names:
        return basename
    if len(leaf_names) == 1:
        return next(iter(leaf_names))
    return None


def promoted(ctx):
    pairs, names = promotion_pairs(ctx)
    return {old for old, _ in pairs}, {new for _, new in pairs}, names


def promotion_pairs(ctx):
    """({(deleted Draft header, added permanent header)}, {old primary type: new primary type})."""
    removed, added = {}, {}
    for edit in ctx.edits.values():
        if edit.old_exists and not edit.new_exists and edit.path.startswith(DRAFT):
            removed[edit.path] = {d.name for d in definitions(edit.old) if d.kind == 'type'}
        if not edit.old_exists and edit.new_exists and ctx.policy.kind(edit.path) == 'header' and not edit.path.startswith(DRAFT):
            added[edit.path] = {d.name for d in definitions(edit.new) if d.kind == 'type'}
    pairs = {(old, new) for old, old_names in removed.items() for new, new_names in added.items()
             if old_names & new_names or posixpath.basename(old) == posixpath.basename(new)}
    # A rename can legitimately change both the header basename and the
    # class spelling. Require an explicit include switch and either an
    # unambiguous primary type per header or no type names in either.
    swapped = set()
    for edit in ctx.edits.values():
        old_paths = {h for _, p, q in include_sites(edit.old)
                     for h in include_targets(edit.path, p, q) if h in removed}
        new_paths = {h for _, p, q in include_sites(edit.new)
                     for h in include_targets(edit.path, p, q) if h in added}
        if len(old_paths) == len(new_paths) == 1:
            old, = old_paths
            new, = new_paths
            if ((not removed[old] and not added[new]) or
                (primary_type(old, removed[old]) and primary_type(new, added[new]))):
                swapped.add((old, new))
    for old, new in sorted(swapped):
        if (sum(a == old for a, _ in swapped) == 1
            and sum(b == new for _, b in swapped) == 1):
            pairs.add((old, new))
    names = {}
    for old, new in sorted(pairs):
        before = primary_type(old, removed[old])
        after = primary_type(new, added[new])
        if before and after and before != after:
            if before in names and names[before] != after:
                names[before] = None
            else:
                names[before] = after
    names = {before:after for before,after in names.items() if after}
    return pairs, names


def semantic_items(source, path, headers=(), renames=None):
    """Retain literal and directive-boundary differences while ignoring comments."""
    omitted_lines = {line for line, target, quoted in include_sites(source)
                     if includes_path(path, target, quoted, headers)}
    starts = dict(source.directives())
    i = 0
    while i < len(source.tokens):
        token = source.tokens[i]
        if i in starts:
            end = starts[i]
            if token.line not in omitted_lines:
                directive = tuple(source.ordered[i:end])
                # Whitespace before the first opening parenthesis changes
                # whether a macro binds parameters or expands as an object.
                if directive[1:2] == ('define',) and directive[3:4] == ('(',):
                    directive += (source.tokens[i+2].stop == source.tokens[i+3].offset,)
                yield directive, token.line
            i = end
        else:
            yield renames.get(token.value, token.value) if renames else token.value, token.line
            i += 1


def source_signature(source, path, headers=(), renames=None):
    return [value for value, _ in semantic_items(source, path, headers, renames)]


def first_semantic_change(edit, old, new):
    matcher = SequenceMatcher(None, old, new)
    index = next((start for tag, _, _, start, _ in matcher.get_opcodes() if tag != 'equal'), 0)
    lines = [line for _, line in semantic_items(edit.new, edit.path)]
    return lines[min(index, len(lines)-1)] if lines else 1


def g6(ctx):
    """Bound source-file scope and recognize narrow Draft migrations."""
    cap = ctx.policy.limits['source_files']
    sources = [edit for edit in ctx.edits.values() if ctx.policy.kind(edit.path) == 'source']
    deleted = {edit.path for edit in ctx.edits.values()
               if edit.old_exists and not edit.new_exists and edit.path.startswith(DRAFT)}
    # At most `cap` edited sources can never exceed the cap.
    if len(sources) > cap:
        old_headers, new_headers, names = promoted(ctx)
        modified = []
        for edit in sources:
            old = source_signature(edit.old, edit.path)
            new = source_signature(edit.new, edit.path)
            if old == new:
                continue
            now_includer = any(includes_path(edit.path, p, q, new_headers)
                               for _, p, q in include_sites(edit.new))
            if now_includer and (
                source_signature(edit.old, edit.path, old_headers, names)
                == source_signature(edit.new, edit.path, new_headers)
            ):
                continue
            modified.append((edit, old, new))
        for edit, old, new in modified[cap:]:
            yield Finding(edit.path, first_semantic_change(edit, old, new), 'G6',
                          f'{len(modified)} source files contain real changes beyond Draft include/use updates. The limit is {cap}.',
                          PROMOTION_FIX)
    if deleted:
        index = ctx.snapshot(deleted=deleted)
        for path, line in index.remaining_includers(ctx.deltas, deleted):
            yield Finding(path, line, 'G6', 'A literal include still points to a deleted Draft header.', PROMOTION_FIX)


@dataclass
class FileFacts:
    defs: tuple
    addresses: frozenset
    includes: tuple
    # Class typedefs as (name, type), kept apart from DEFS so G7 does not count them.
    aliases: tuple = ()


def address_components(spelling, pattern):
    """Recognize exact names and whole components of compiler decorations."""
    if not isinstance(spelling, str):
        raise TypeError
    if pattern.fullmatch(spelling):
        yield spelling
    if spelling.startswith("?"):
        body = re.sub(r"^\?\?(?:[01]|_[7EGSR][0-4]?)|^\?{1,2}\$?", "", spelling, count=1)
        head = body.split("@@", 1)[0]
        yield from (item for item in head.split("@") if pattern.fullmatch(item))
        # Signature components occur after V/U/T/W type encodings.
        for item in re.findall(r"(?<!\w)[VUTW](\w+)@|[A-Z][VUTW]((?:_?G?Rva|_?rva|RVA)\w+)@", body):
            name = next(value for value in item if value)
            if pattern.fullmatch(name):
                yield name
    if spelling.startswith("_"):
        name = spelling[1:].split("@", 1)[0]
        if pattern.fullmatch(name):
            yield name

class LedgerAddresses:
    """Decode address components only for the names G8 actually asks about."""

    def __init__(self, spellings, pattern):
        self._spellings = spellings
        self._pattern = pattern
        self._accepted = None
        self._queries = 0

    def accepts(self, names):
        """The subset of names that the full accepted table contains."""
        wanted = frozenset(names)
        if not wanted:
            return frozenset()
        if self._accepted is not None:
            return wanted & self._accepted
        self._queries += 1
        if self._queries > 4 or len(wanted) > 256:
            return wanted & self.resolve()
        # Every component address_components yields is a substring of its
        # spelling, so a spelling without any wanted name cannot supply one.
        if len(wanted) == 1:
            needle = next(iter(wanted))
            hits = (spelling for spelling in self._spellings if needle in spelling)
        else:
            search = re.compile('|'.join(re.escape(name) for name in sorted(wanted))).search
            hits = (spelling for spelling in self._spellings if search(spelling) is not None)
        found = set()
        for spelling in hits:
            for name in address_components(spelling, self._pattern):
                if name in wanted:
                    found.add(name)
            if len(found) == len(wanted):
                break
        return frozenset(found)

    def resolve(self):
        if self._accepted is None:
            self._accepted = frozenset(name for spelling in self._spellings
                                       for name in address_components(spelling, self._pattern))
            self._spellings = None
        return self._accepted


@dataclass(frozen=True)
class LedgerNames:
    addresses: LedgerAddresses
    void_abi_rows: frozenset[tuple[int, str]]
    unique_header_void_names: frozenset[str]
    c_linkage: frozenset[str] = frozenset()

    @property
    def accepted(self):
        return self.addresses.resolve()


C_SYMBOL = re.compile(r'[_@]([A-Za-z_]\w*?)(?:@\d+)?')
# A decorated member function: ?name@Class@ or a special member ??0Class@, ??_GClass@, then the scopes and an
# access code A-X (Y and Z are free functions). Group 1 is the innermost class.
MEMBER_SYMBOL = re.compile(r'\?(?:[A-Za-z_]\w*@|\?(?:_[0-9A-Z]|[0-9A-Z]))([A-Za-z_]\w*)@(?:[A-Za-z_]\w*@)*@[A-X]')


def class_units(raw):
    """{class name: {unit: owned rows}} of a ledger: where the ledger places each class's member functions."""
    units = defaultdict(Counter)
    try:
        ledger = json.loads(raw)
        tus = {o.get('object_id'): o.get('tu') for o in ledger.get('objects', ()) if isinstance(o, dict)}
        for row in ledger['rows']:
            if row.get('role') != 'owned' or not isinstance(row['name'], str):
                continue
            found = MEMBER_SYMBOL.match(row['name'])
            unit = tus.get(row.get('object'))
            if found and isinstance(unit, str):
                units[found.group(1)][unit] += 1
    except (TypeError, ValueError, KeyError, AttributeError) as error:
        raise ObjectError('The trusted base ledger has an invalid row table.') from error
    return {name: dict(counts) for name, counts in units.items()}


def c_object(entry):
    """True for a ledger object compiled as C, supplied by a prebuilt library or imported."""
    paths = [str(entry.get('tu') or ''), str(entry.get('path') or '')]
    return any(p.lower().endswith('.c') or '.lib/' in p.lower() or p.startswith('import/') for p in paths)


_MAX_NEEDLES = 16
_RAW_SPLICE = re.compile(rb"\\\r?\n")  # the splice cpp.SPLICE reads (VC++ 7.1)
_CLEAN_ANGLE_INCLUDE = re.compile(
    rb"^[ \t]*(?:#|%:|(?:\?\?=))[ \t]*include[ \t]*<([A-Za-z0-9_./+-]+)>[ \t]*(?://[^\r\n]*)?\r?$"
)


def _needle_matcher(needles):
    """None means full coverage. An empty set needs no additional files."""
    if needles is None:
        return None
    if len(needles) == 1:
        needle = next(iter(needles))
        return lambda path, text: needle in text
    return lambda path, text: any(word in text for word in needles)


def _alias_matcher(names):
    """Match a file that may typedef one of NAMES: typedef ... Name;. A file without one has no alias of
    them, so it can stay deferred for every other lookup."""
    if not names:
        return lambda path, text: False
    words = b'|'.join(re.escape(name.encode('utf-8')) for name in sorted(names))
    pattern = re.compile(rb'\btypedef\b[^;{}]*?\b(?:' + words + rb')\b[^;{}]*;')
    return lambda path, text: b'typedef' in text and pattern.search(text) is not None


def _include_matcher(deleted):
    """Defer files only when their literal includes cannot resolve to a deleted header."""
    leaves = {posixpath.basename(path) for path in deleted}
    # Trigraphs and digraphs can produce characters absent from the raw filename.
    if any(leaf in ('', '.', '..') or set(leaf).intersection('#\\^[]|{}~\r\n\x00/') for leaf in leaves):
        return None
    try:
        literal = _needle_matcher(tuple(leaf.encode('utf-8') for leaf in sorted(leaves)))
    except UnicodeEncodeError:
        return None
    prefixes = tuple(path + '/' for path in deleted)

    def may_include(path, text):
        if path.startswith(prefixes) or literal(path, text):
            return True
        if b'include' not in text or b'<' not in text:
            return False
        # include_sites joins angle-bracket tokens. Defer only clean paths
        # whose basename had to occur literally after line splicing.
        for line in text.split(b'\n'):
            if b'include' in line and b'<' in line:
                clean = _CLEAN_ANGLE_INCLUDE.fullmatch(line)
                if clean is None or b'//' in clean.group(1):
                    return True
        return False

    return may_include


class Index:
    """An object-backed index. Replay advances it by tree delta to reuse parsed blobs.

    A lookup for specific names or deleted headers parses only the base files
    that can contribute to it. Other files stay deferred until a later lookup
    needs them; their facts are identical whenever they are parsed.
    """

    def __init__(self, repo, policy):
        self.repo, self.policy = repo, policy
        # Own the caches here. A process-wide cached bound method would keep
        # earlier repositories and their deferred blobs alive.
        self.facts = lru_cache(maxsize=11000)(self.facts)
        self.base_ledger = lru_cache(maxsize=24)(self.base_ledger)
        self.ledger_class_units = lru_cache(maxsize=2)(self.ledger_class_units)
        self.accepted_symbols = lru_cache(maxsize=8)(self.accepted_symbols)
        self._pending_addresses = None
        self._reset_tree()

    def _reset_tree(self):
        self.revision = None
        self.files = {}
        self.defs = defaultdict(dict)
        self.aliases = defaultdict(dict)
        self.addresses = Counter()
        self._deferred = {}
        self._searched = set()

    def facts(self, oid, is_c):
        _, raw = self.repo.blob(oid, self.policy.limits['bytes_per_file'])
        if raw is None:
            return FileFacts((), frozenset(), ())
        try:
            source = Source(decode(raw), raw_strings=False)
        except UnicodeDecodeError:
            return FileFacts((), frozenset(), ())
        found = tuple(definitions(source, is_c=is_c, aliases=True))
        return FileFacts(
            tuple(d for d in found if d.kind != 'alias'),
            frozenset(t.value for t in source.tokens if t.kind == 'word' and self.policy.address.fullmatch(t.value)),
            tuple(include_sites(source)),
            tuple((d.name, d.target) for d in found if d.kind == 'alias'),
        )

    def change(self, path, entry):
        self._deferred.pop(path, None)
        old = self.files.pop(path, None)
        if old:
            self.addresses.subtract(old.addresses)
            for d in old.defs:
                owners = self.defs.get((d.kind, d.name, d.internal))
                if owners is not None:
                    owners.pop(path, None)
            for name, _ in old.aliases:
                self.aliases.get(name, {}).pop(path, None)
        if entry and entry.regular and self.policy.kind(path):
            facts = self.facts(entry.oid, path.lower().endswith('.c'))
            self.files[path] = facts
            self.addresses.update(facts.addresses)
            defs = Counter((d.kind, d.name, d.internal) for d in facts.defs)
            for key, count in defs.items():
                self.defs[key][path] = count
            for name, target in facts.aliases:
                self.aliases[name][path] = target

    def _needles(self, names):
        """A simple definition or address must spell its final identifier literally.

        Namespace qualification keeps that token intact. Operators, templates
        and broad queries use the full index. Bound the total number of passes
        over deferred blobs over the lifetime of this index.
        """
        if names is None:
            return None
        needles = set()
        for name in names:
            leaf = name.rsplit('::', 1)[-1]
            if len(leaf) > 256 or not IDENT.fullmatch(leaf):
                return None
            needles.add(leaf.encode('utf-8'))
            if len(needles | self._searched) > _MAX_NEEDLES:
                return None
        return needles - self._searched

    @staticmethod
    def _search_text(raw):
        # Only splicing can join identifier fragments. Apply the lexer's
        # translation phases before ruling out a spelling, including ??/ and CRLF.
        if raw is None:
            return b''
        if b'??/' not in raw and (b'\\' not in raw or _RAW_SPLICE.search(raw) is None):
            return raw
        try:
            text = decode(raw)
        except UnicodeDecodeError:
            return b''  # Same as facts() for an uninspectable base blob.
        # The hosted header probe can already have the generated cpp module
        # loaded. Both lexers expose Source.logical and the same splice pattern.
        logical = Source(text, raw_strings=False).logical if '??' in text else SPLICE.sub('', text)
        return raw if logical == text else logical.encode('utf-8')

    def _populate(self, revision, matcher):
        entries = [(path, entry) for path, entry in self.repo.tree(revision, 'src', 'include')
                   if entry.regular and self.policy.kind(path)]
        oids = (entry.oid for _, entry in entries)
        limit = self.policy.limits['bytes_per_file']
        batch = getattr(self.repo, 'blobs', None)
        blobs = batch(oids, limit) if callable(batch) else (self.repo.blob(oid, limit) for oid in oids)
        budget = 128 << 20
        for (path, entry), (_, raw) in zip(entries, blobs, strict=True):
            if matcher is not None:
                text = self._search_text(raw)
                if len(text) <= budget and not matcher(path, text):
                    budget -= len(text)
                    self._deferred[path] = entry, text
                    continue
            self.change(path, entry)

    def move(self, revision, names=None, *, deleted=None, aliases=None):
        """Cover requested identifiers or deleted includes, or materialize the whole tree. ALIASES covers
        only the class typedefs of those names, a far narrower search than the names themselves."""
        try:
            if aliases is not None:
                needles = {b''}
                matcher = _alias_matcher(aliases)
            else:
                # If both dimensions are requested, materialize the union conservatively.
                needles = self._needles(names) if not deleted else None
                matcher = (_include_matcher(deleted) if deleted and names is None
                           else _needle_matcher(needles))
            if self.revision is None:
                self._populate(revision, matcher)
            else:
                if self.revision != revision:
                    # Always parse changes so previous negative lookups remain valid.
                    for delta in self.repo.diff(self.revision, revision):
                        self.change(delta.path, delta.new)
                if needles is None or needles:
                    for path, (entry, text) in tuple(self._deferred.items()):
                        if matcher is None or matcher(path, text):
                            self.change(path, entry)
            self.revision = revision
            if needles and aliases is None:
                self._searched.update(needles)
        except Exception:
            # A failed delta must not leave partially updated facts eligible for reuse.
            self._reset_tree()
            raise

    def remaining_includers(self, deltas, deleted):
        changed = {d.path: d.new for d in deltas}
        for path in sorted(self.files.keys() | changed.keys()):
            if path in changed:
                entry = changed[path]
                if not entry or not entry.regular or not self.policy.kind(path):
                    continue
                facts = self.facts(entry.oid, path.lower().endswith('.c'))
            else:
                facts = self.files[path]
            for line, spelling, quoted in facts.includes:
                if includes_path(path, spelling, quoted, deleted):
                    # Do not report a lower-priority deleted spelling if a same-name
                    # local header exists. Literal nonlocal paths are still checked.
                    targets = list(include_targets(path, spelling, quoted))
                    actual = next((t for t in targets
                                   if t in self.files or t in self._deferred or t in deleted), None)
                    if actual in deleted:
                        yield path, line

    def base_ledger(self, oid):
        # Retain raw spellings for at most one ledger. Compact a previous
        # table before loading another.
        if self._pending_addresses is not None:
            self._pending_addresses.resolve()
        _, raw = self.repo.read_blob(oid, 1 << 30)
        spellings, native_abi, c_linkage = [], set(), set()
        remember = spellings.append
        c_symbol = C_SYMBOL.fullmatch
        decorated = void_abi.DECORATED.fullmatch
        try:
            ledger = json.loads(raw)
            c_objects = {o.get("object_id") for o in ledger.get("objects", ()) if isinstance(o, dict) and c_object(o)}
            for row in ledger["rows"]:
                in_c = row.get("object_id") in c_objects or row.get("role") == "import_thunk"
                owned = row.get("role") == "owned"
                for spelling in (row["name"], *row["accepted_names"]):
                    # address_components refuses the same spellings when G8 decodes them.
                    if not isinstance(spelling, str):
                        raise TypeError
                    remember(spelling)
                    plain = c_symbol(spelling) if in_c else None
                    if plain:
                        c_linkage.add(plain.group(1))
                    if owned and ("PAX" in spelling or "PBX" in spelling) and decorated(spelling):
                        native_abi.add((int(row["rva"], 16), spelling))
        except (TypeError, ValueError, KeyError) as error:
            raise ObjectError("The trusted base ledger has an invalid name table.") from error
        addresses_per_name = Counter(spelling for _, spelling in native_abi)
        unique = frozenset(spelling for spelling, count in addresses_per_name.items() if count == 1)
        self._pending_addresses = LedgerAddresses(spellings, self.policy.address)
        return LedgerNames(self._pending_addresses, frozenset(native_abi), unique, frozenset(c_linkage))

    def accepted(self, oid):
        return self.base_ledger(oid).accepted

    def ledger_class_units(self, oid):
        """class_units of the trusted ledger blob OID, read only for foreign_method (Issue #2795)."""
        return class_units(self.repo.read_blob(oid, 1 << 30)[1])

    def accepted_symbols(self, oid):
        if oid is None:
            return frozenset()
        _, raw = self.repo.read_blob(oid, 128 << 20)
        try:
            symbols = json.loads(raw)["symbols"]
            if not isinstance(symbols, dict):
                raise TypeError
            accepted = set()
            for spelling, record in symbols.items():
                candidates = record["candidates"]
                if not isinstance(candidates, list):
                    raise TypeError
                if candidates:
                    accepted.update(address_components(spelling, self.policy.address))
            return frozenset(accepted)
        except (TypeError, ValueError, KeyError) as error:
            raise ObjectError("The trusted base symbol ledger has an invalid name table.") from error

def g7(ctx):
    """Refuse source-local type definitions and duplicate shared definitions."""
    for edit in ctx.edits.values():
        if ctx.policy.kind(edit.path) == 'source':
            for line, (category, name) in paired_surplus(list(type_sites(edit.old)), type_sites(edit.new)):
                spelling = f' {name}' if name else ''
                yield Finding(edit.path, line, 'G7', f'New {category}{spelling} definition is in a source file.',
                              'Define the type once in the appropriate shared header and include that header.')
    changes = defaultdict(dict)
    added = defaultdict(list)
    for edit in ctx.edits.values():
        is_c = edit.path.lower().endswith('.c')
        old, new = (tuple(definitions(source, is_c=is_c)) for source in (edit.old, edit.new))
        grouped = defaultdict(list)
        for d in new:
            grouped[(d.kind, d.name, d.internal)].append(d.line)
        old_counts = Counter((d.kind, d.name, d.internal) for d in old)
        lines = edit.added_lines()
        for key in old_counts.keys() | grouped.keys():
            count = len(grouped[key])
            changes[key][edit.path] = count
            if count > old_counts[key]:
                positions = [line for line in grouped[key] if line in lines] or grouped[key]
                added[key].extend((edit.path, line) for line in positions[-(count-old_counts[key]):])
    if not added:
        return
    # Internal definitions are scoped to their exact path, so only external
    # definitions need a base-tree lookup.
    external = {name for _, name, internal in added if not internal}
    index = ctx.snapshot(external) if external else None
    for key, positions in sorted(added.items()):
        kind, name, internal = key
        counts = changes[key] if internal else index.defs.get(key, {}) | changes[key]
        for path, line in positions:
            others = () if internal else sorted(p for p, count in counts.items() if count and p != path)
            if others or counts[path] > 1:
                other = others[0] if others else path
                remedy = 'Keep one definition and include its shared declaration.'
                if other.startswith(DRAFT) and not path.startswith(DRAFT):
                    remedy = f'Move all includers to the permanent header and delete {other} in this change.'
                yield Finding(path, line, 'G7', f'The {kind} {name} already has a definition in {other}.', remedy)


def g8(ctx):
    """Refuse new address-shaped names absent from the trusted ledger, address runs hidden in other names,
    offset-shaped names behind macros, and unverified renames of offset-shaped members and placeholder
    enumerators (name_table)."""
    yield from ledger_address_names(ctx)
    yield from address_run_names(ctx)
    yield from offset_macro_aliases(ctx)
    yield from naming_changes(ctx)


def ledger_address_names(ctx):
    pattern = ctx.policy.address
    candidates = defaultdict(list)
    for edit in ctx.edits.values():
        old = {t.value for t in edit.old.tokens if t.kind == 'word' and pattern.fullmatch(t.value)}
        for token in edit.new.tokens:
            if token.kind == 'word' and pattern.fullmatch(token.value) and token.value not in old:
                if not candidates[token.value] or candidates[token.value][-1][0] != edit.path:
                    candidates[token.value].append((edit.path, token.line))
    if not candidates:
        return
    index = ctx.snapshot(candidates)
    new = {name: places for name, places in candidates.items() if not index.addresses[name]}
    if not new:
        return
    accepted = index.base_ledger(ctx.repo.ledger_oid(ctx.base)).addresses.accepts(new)
    if not new.keys() <= accepted:
        oid = ctx.repo.ledger_oid(ctx.base, 'config/symbols.json', optional=True)
        accepted |= index.accepted_symbols(oid)
    for name, places in sorted(new.items()):
        if name not in accepted:
            for path, line in places:
                yield Finding(path, line, 'G8', f'New address-shaped identifier {name} is absent from the base ledger.',
                              'Use an evidenced name or seek an accepted ledger spelling from a maintainer.')


ADDRESS_RUN_FIX = ('Use an evidenced name, or the exact spelling the ledger records for this address. '
                   'An address hidden inside another name (g_Va00123456, method_005C815B) is still an address name.')


def ledger_mentions(ctx, names):
    """The subset of NAMES the base ledger spells as a whole identifier component (map.json, symbols.json)."""
    found = set()
    for path, optional in (('config/map.json', False), ('config/symbols.json', True)):
        oid = ctx.repo.ledger_oid(ctx.base, path, optional=optional)
        if oid is None:
            continue
        raw = ctx.repo.read_blob(oid, 1 << 30)[1] or b''
        for name in names - found:
            if re.search(rb'(?<![A-Za-z0-9_])' + re.escape(name.encode('ascii')) + rb'(?![A-Za-z0-9_])', raw):
                found.add(name)
    return found


def base_mentions(ctx, names):
    """The subset of NAMES some base-tree source or header already spells: using an existing name adds none."""
    entries = [entry for path, entry in ctx.repo.tree(ctx.base, 'src', 'include')
               if entry.regular and ctx.policy.kind(path)]
    found, wanted = set(), set(names)
    needles = re.compile(rb'(?<![A-Za-z0-9_])(' + b'|'.join(re.escape(n.encode('ascii')) for n in sorted(wanted))
                         + rb')(?![A-Za-z0-9_])')
    limit = ctx.policy.limits['bytes_per_file']
    batch = getattr(ctx.repo, 'blobs', None)
    blobs = batch((e.oid for e in entries), limit) if callable(batch) else (ctx.repo.blob(e.oid, limit) for e in entries)
    for _, raw in blobs:
        if raw and len(found) < len(wanted):
            found.update(match.decode('ascii') for match in needles.findall(raw))
    return found


def address_run_names(ctx):
    """New identifiers that embed a 00-prefixed 8-hex address run outside the G8 address patterns."""
    pattern = ctx.policy.address
    candidates = defaultdict(list)
    for edit in ctx.edits.values():
        if edit.path.startswith(ctx.policy.vendored):
            continue
        old = {t.value for t in edit.old.tokens if t.kind == 'word' and rva_regions.ADDRESS_RUN.search(t.value)}
        for token in edit.new.tokens:
            value = token.value
            if (token.kind == 'word' and value not in old and value.isascii()
                    and rva_regions.ADDRESS_RUN.search(value) and not pattern.fullmatch(value)):
                if not candidates[value] or candidates[value][-1][0] != edit.path:
                    candidates[value].append((edit.path, token.line))
    if not candidates:
        return
    names = set(candidates)
    names -= ledger_mentions(ctx, names)
    if names:
        names -= base_mentions(ctx, names)
    for name in sorted(names):
        where = ', '.join(f'{run} ({region or "outside the image"})' for run, region in rva_regions.address_runs(name))
        for path, line in candidates[name]:
            yield Finding(path, line, 'G8', f'New identifier {name} embeds the address {where} and is absent from '
                                            'the base ledger.', ADDRESS_RUN_FIX)


def offset_macros(source):
    """Fingerprints of the #define directives whose replacement list spells an OFFSET_SHAPED name."""
    values = source.ordered
    found = []
    for start, end in source.directives():
        if values[start+1:start+2] != ('define',) or end - start < 3:
            continue
        body = replacement_start(source, start, end)
        if any(source.tokens[k].kind == 'word' and debt_inventory.is_offset_shaped(values[k])
               for k in range(body, end)):
            found.append((source.tokens[start].line, values[start:end]))
    return found


def offset_macro_aliases(ctx):
    """A macro that spells an offset-shaped member, #define m_health m_unk28, renames it without evidence.
    Counted per exact directive, so an unchanged or moved existing macro is not new."""
    for edit in ctx.edits.values():
        if edit.path.startswith(ctx.policy.vendored) or ('#' not in edit.new.ordered and '%:' not in edit.new.ordered):
            continue
        old = Counter(fingerprint for _, fingerprint in offset_macros(edit.old))
        for line, fingerprint in offset_macros(edit.new):
            if old[fingerprint]:
                old[fingerprint] -= 1
                continue
            yield Finding(edit.path, line, 'G8', 'Added offset-shaped member name behind a macro.',
                          'Use the member name itself. A macro alias renames an offset-shaped member without '
                          f'the evidence that {name_table.MEMBER_PATH} records.')


def naming_changes(ctx):
    """name_table's blocking naming rules over every class and enum in the changed files. The advisory counts
    are kept on CTX for the source-debt summary."""
    sides = {'old': {}, 'new': {}}
    for edit in ctx.edits.values():
        if edit.path.startswith(ctx.policy.vendored) or not ctx.policy.kind(edit.path):
            continue
        if edit.old.ordered == edit.new.ordered:
            continue
        if edit.old_exists:
            sides['old'][edit.path] = edit.old
        if edit.new_exists:
            sides['new'][edit.path] = edit.new
    ctx.naming_advisories = {}
    if not sides['old'] and not sides['new']:
        return
    before, after = (name_table.members_by_owner(sides[key]) for key in ('old', 'new'))
    enums_before, enums_after = (name_table.enums_by_name(sides[key]) for key in ('old', 'new'))
    _, renames = promotion_pairs(ctx)
    tables = name_table.Tables(ctx.repo, ctx.base)
    blocks, advisories = name_table.analyse(before, after, tables, enums_before=enums_before,
                                            enums_after=enums_after, renames=renames)
    ctx.naming_advisories = dict(advisories)
    for block in blocks:
        yield Finding(block.path, block.line, 'G8', block.message, block.remedy)


GATES = (g1, g2, g3, g4, g5, g6, g7, g8)
