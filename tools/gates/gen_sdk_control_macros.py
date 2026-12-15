#!/usr/bin/env python3
"""Generate sdk_control_macros.json from the verified VC++ 7.1 SDK roots and include/upstream/.

The source gate never preprocesses. A macro from a compiler, SDK or vendored
header can still spell a compiler control, a linkage specification or a
statement delimiter once a translation unit expands it. This generator lexes
every #define in the five header roots the compiler reads (the VC++ 7.1
include directory, its Platform SDK, the DirectX SDK, STLport 4.6 and the
repository's include/upstream/) and records three closed name sets:

(i)   control_keyword_macros: a replacement list spells a compiler control
      keyword, or names another such macro (transitive callers), and
      force_inline_macros for __forceinline;
(ii)  paste_stringize_macros: a ## paste can form a control spelling, or a
      #parameter stringizes outside any group, plus only the callers that
      forward a parameter to one or alias one directly;
(iii) sdk_delimiter_macros: a replacement list holds ;, {, }, a top-level
      comma or an unbalanced parenthesis, with every transitive caller.

Run it with the roots recorded by tools/local_check/setup_toolchain.py. The
--check mode regenerates the table and compares it with the committed file.
"""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))

from cpp import Source  # noqa: E402

SCHEMA = 'bfme2-sdk-control-macros/1'
OUTPUT = HERE / 'sdk_control_macros.json'
CONFIG_ENV = 'BFME_LOCAL_CHECK_CONFIG'

# The same 19 __declspec specifiers and 25 #pragma names rules.py bans as macro names.
DECLSPEC_SPECIFIER_NAMES = (
    'naked', 'noinline', 'dllexport', 'dllimport', 'selectany', 'align', 'allocate', 'novtable', 'nothrow',
    'thread', 'deprecated', 'uuid', 'noreturn', 'property', 'restrict', 'noalias', 'safebuffers', 'appdomain',
    'process',
)
PRAGMA_MACRO_NAMES = (
    'optimize', 'comment', 'inline_depth', 'inline_recursion', 'auto_inline', 'code_seg', 'data_seg', 'bss_seg',
    'const_seg', 'section', 'init_seg', 'intrinsic', 'function', 'check_stack', 'pointers_to_members', 'vtordisp',
    'runtime_checks', 'strict_gs_check', 'fenv_access', 'float_control', 'fp_contract', 'once', 'pack', 'warning',
    'pragma',
)
INHERITANCE = tuple(prefix + kind + '_inheritance' for prefix in ('_', '__')
                    for kind in ('single', 'multiple', 'virtual'))
# A replacement list holding one of these makes its macro a control macro.
CONTROL_KEYWORDS = frozenset({
    'extern', '__declspec', '_declspec', 'asm', '__asm', '_asm', '__asm__', '_assume', '__assume',
    '__pragma', '_Pragma', '_emit', '__emit', '__emit__', '__if_exists', '__if_not_exists', '__identifier',
    *INHERITANCE,
})
FORCE_KEYWORDS = frozenset({'__forceinline', '_forceinline'})
# Spellings a ## paste must not be able to form (rules.py PASTED_CONTROLS before the SDK table).
STATIC_TARGETS = frozenset({
    'asm', '__asm', '_asm', '__asm__', '_emit', '__emit', '__emit__', '__declspec', '_declspec', '__attribute',
    '__attribute__', '__alias', '__alias__', 'alias', 'weakref', '__weakref__', 'selectany', '__selectany__',
    'naked', '__naked__', '__pragma', '_Pragma', 'noinline', '__noinline', '__noinline__', 'WWINLINE',
    *CONTROL_KEYWORDS, *FORCE_KEYWORDS, *DECLSPEC_SPECIFIER_NAMES, *PRAGMA_MACRO_NAMES,
})
# Stringizing inside a call (assert(#expr)) builds a message, never a declaration.
OPEN = {'(': ')', '[': ']', '{': '}'}


def config_path(environ=None):
    """The local check configuration path, as tools/local_check/verify_toolchain.py writes it."""
    env = os.environ if environ is None else environ
    if env.get(CONFIG_ENV):
        return Path(env[CONFIG_ENV])
    home = Path.home()
    if os.name == 'nt':
        base = Path(env['LOCALAPPDATA']) if env.get('LOCALAPPDATA') else home / 'AppData' / 'Local'
    else:
        base = Path(env['XDG_CONFIG_HOME']) if env.get('XDG_CONFIG_HOME') else home / '.config'
    return base / 'bfme2-rebuild' / 'toolchain.json'


def sdk_roots(config):
    """The four compiler header roots a translation unit can read, from a verified toolchain.json."""
    roots = json.loads(Path(config).read_text(encoding='utf-8'))['roots']
    vc71 = Path(roots['vc71']) / 'Vc7'
    psdk = Path(roots['psdk']) if roots.get('psdk') else vc71 / 'PlatformSDK'
    return {
        'vc71': vc71 / 'include',
        'psdk': psdk / 'Include',
        'dxsdk': Path(roots['dxsdk']) / 'Include',
        'stlport46': Path(roots['stlport46']) / 'stlport',
    }


def normalized(raw):
    """Header text with LF line ends, or None for a binary file."""
    if b'\0' in raw:
        return None
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = raw.decode('latin-1')
    return text.replace('\r\n', '\n').replace('\r', '\n')


def root_files(root):
    """(relative path, text) for every regular text file below ROOT, ordered by case-sensitive POSIX path.

    Path objects compare case-insensitively on Windows, so the order is taken from the strings.
    """
    files = []
    for path in Path(root).rglob('*'):
        if path.is_file():
            text = normalized(path.read_bytes())
            if text is not None:
                files.append((path.relative_to(root).as_posix(), text))
    return sorted(files)


def upstream_files(repo):
    """Tracked include/upstream/ files read from the index, independent of checkout line endings."""
    listing = subprocess.run(['git', '-C', str(repo), 'ls-files', '-s', '-z', '--', 'include/upstream'],
                             check=True, capture_output=True).stdout
    files = []
    for record in filter(None, listing.split(b'\0')):
        meta, name = record.split(b'\t', 1)
        mode, oid, _ = meta.split()
        if mode not in (b'100644', b'100755'):
            continue
        raw = subprocess.run(['git', '-C', str(repo), 'cat-file', 'blob', oid.decode('ascii')],
                             check=True, capture_output=True).stdout
        text = normalized(raw)
        if text is not None:
            files.append((name.decode('utf-8').removeprefix('include/upstream/'), text))
    return sorted(files)


def listing_digest(files):
    entries = [[name, sha256(text.encode('utf-8')).hexdigest()] for name, text in files]
    return sha256(json.dumps(entries, separators=(',', ':')).encode('utf-8')).hexdigest()


def macro_definitions(text):
    """Yield (name, parameters or None, replacement token values, replacement token kinds)."""
    source = Source(text, raw_strings=False)
    tokens = source.tokens
    for start, end in source.directives():
        if end - start < 3 or tokens[start + 1].value != 'define' or tokens[start + 2].kind != 'word':
            continue
        name = tokens[start + 2]
        body = start + 3
        parameters = None
        if body < end and tokens[body].value == '(' and tokens[body].offset == name.stop:
            close = next((i for i in range(body + 1, end) if tokens[i].value == ')'), None)
            if close is None:
                continue
            parameters = tuple('__VA_ARGS__' if t.value == '...' else t.value
                               for t in tokens[body + 1:close] if t.value != ',')
            body = close + 1
        replacement = tokens[body:end]
        yield (name.value, parameters, tuple(t.value for t in replacement),
               tuple(t.kind for t in replacement))


def paste_can_form(parts, parameters, names):
    """The same bounded literal/argument match as rules.paste_can_form."""
    for name in names:
        offsets = {0}
        for part in parts:
            if part in parameters:
                offsets = set(range(min(offsets), len(name) + 1))
            else:
                offsets = {at + len(part) for at in offsets if name.startswith(part, at)}
            if not offsets:
                break
        if len(name) in offsets:
            return True
    return False


def pastes(values):
    """Each maximal a ## b ## c run as its operand list."""
    cursor = 0
    while cursor < len(values):
        if values[cursor] != '##':
            cursor += 1
            continue
        parts = [values[cursor - 1]] if cursor else ['']
        while cursor < len(values) and values[cursor] == '##':
            parts.append(values[cursor + 1] if cursor + 1 < len(values) else '')
            cursor += 2
        yield parts


def stringizes_unwrapped(values, parameters):
    """True when a #parameter sits outside every (...), [...] and {...} group."""
    if parameters is None:
        return False
    depth = 0
    for i, value in enumerate(values):
        if value in OPEN:
            depth += 1
        elif value in (')', ']', '}'):
            depth -= 1
        elif value == '#' and depth <= 0 and i + 1 < len(values) and values[i + 1] in parameters:
            return True
    return False


def delimits(values, kinds):
    """True when a replacement list holds ;, {, }, a top-level comma or an unbalanced parenthesis."""
    depth = parens = 0
    for value, kind in zip(values, kinds):
        if kind == 'literal':
            continue
        if value in (';', '{', '}'):
            return True
        if value in ('(', '['):
            depth += 1
            parens += value == '('
        elif value in (')', ']'):
            depth -= 1
            parens -= value == ')'
            if parens < 0:
                return True
        elif value == ',' and depth == 0:
            return True
    return parens != 0


def references(values, kinds, parameters):
    params = set(parameters or ())
    return {v for v, k in zip(values, kinds) if k == 'word' and v not in params}


def forwards(values, kinds, parameters, targets):
    """Names in TARGETS this replacement list forwards a parameter to, or aliases exactly."""
    found = set()
    if len(values) == 1 and kinds[0] == 'word' and values[0] in targets:
        found.add(values[0])
    if not parameters:
        return found
    params = set(parameters)
    for i, value in enumerate(values):
        if value not in targets or values[i + 1:i + 2] != ('(',):
            continue
        depth, j = 0, i + 1
        while j < len(values):
            if values[j] == '(':
                depth += 1
            elif values[j] == ')':
                depth -= 1
                if depth == 0:
                    break
            j += 1
        if params.intersection(values[i + 2:j]):
            found.add(value)
    return found


def closure(seeds, callers):
    """Every name reachable from SEEDS through CALLERS, a {callee: {caller, ...}} map."""
    done, work = set(seeds), list(seeds)
    while work:
        for caller in callers.get(work.pop(), ()):
            if caller not in done:
                done.add(caller)
                work.append(caller)
    return done


def classify(definitions):
    """The three name sets of sdk_control_macros.json from (name, parameters, values, kinds) rows."""
    callers = {}
    for name, parameters, values, kinds in definitions:
        for callee in references(values, kinds, parameters):
            callers.setdefault(callee, set()).add(name)

    control = closure({name for name, _, values, _ in definitions if CONTROL_KEYWORDS.intersection(values)},
                      callers)
    force = closure({name for name, _, values, _ in definitions if FORCE_KEYWORDS.intersection(values)},
                    callers) - control

    targets = STATIC_TARGETS | control | force
    direct = set()
    for name, parameters, values, _ in definitions:
        params = set(parameters or ())
        if any(paste_can_form(parts, params, targets) for parts in pastes(values)):
            direct.add(name)
        elif stringizes_unwrapped(values, params):
            direct.add(name)
    paste = set(direct)
    while True:
        grown = {name for name, parameters, values, kinds in definitions
                 if name not in paste and forwards(values, kinds, parameters, paste)}
        if not grown:
            break
        paste |= grown

    delimiter = closure({name for name, _, values, kinds in definitions if delimits(values, kinds)}, callers)
    return control, force, paste, delimiter


def generate(roots, repo=REPO):
    """The JSON table for the four compiler roots plus the repository's include/upstream/."""
    trees = {name: root_files(path) for name, path in sorted(roots.items())}
    trees['upstream'] = upstream_files(repo)
    definitions = [row for files in trees.values() for _, text in files for row in macro_definitions(text)]
    control, force, paste, delimiter = classify(definitions)
    return {
        'schema': SCHEMA,
        'roots': {name: {'files': len(files), 'sha256': listing_digest(files)} for name, files in trees.items()},
        'control_keyword_macros': sorted(control),
        'force_inline_macros': sorted(force),
        'paste_stringize_macros': sorted(paste),
        'sdk_delimiter_macros': sorted(delimiter),
    }


def encode(table):
    return json.dumps(table, indent=1, sort_keys=True, ensure_ascii=True) + '\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--toolchain', type=Path, default=None,
                        help='toolchain.json written by tools/local_check/setup_toolchain.py')
    parser.add_argument('--output', type=Path, default=OUTPUT)
    parser.add_argument('--check', action='store_true', help='compare with OUTPUT instead of writing it')
    args = parser.parse_args(argv)
    config = args.toolchain or config_path()
    roots = sdk_roots(config)
    missing = [str(path) for path in roots.values() if not path.is_dir()]
    if missing:
        print('Missing SDK include roots: ' + ', '.join(missing), file=sys.stderr)
        return 2
    data = encode(generate(roots))
    if args.check:
        if args.output.read_text(encoding='utf-8') != data:
            print(f'{args.output} differs from the regenerated table.', file=sys.stderr)
            return 1
        return 0
    args.output.write_text(data, encoding='utf-8', newline='\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
