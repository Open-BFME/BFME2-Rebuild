"""Lexer, policy-seal and SDK-macro closures of the source gate and the compiler intake wall."""

import ast
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from cpp import Source
from gate import POLICY_FILES
import gen_sdk_control_macros as gen
import rules
from rules import Edit, Policy, forbidden, g3

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'ci' / 'managed-nt2'))
import pool_protocol  # noqa: E402

CONFIG = json.loads((HERE / 'config.json').read_text(encoding='utf-8'))
POLICY = Policy(CONFIG)
SEED = 'src/Game/Subject.cpp'
PRODUCERS = (ROOT / 'ci/managed-check/header_h2_action.py', ROOT / 'ci/managed-check/header_trusted_action.py')
SEARCH = (ROOT / 'ci/managed-check', ROOT / 'ci/managed-nt2', HERE, ROOT / 'tools/judge')
HEADER_MODULES = {'header_checks.py', 'header_draft.py', 'header_force_evidence.py', 'header_inline.py',
                  'header_inline_context.py', 'header_inline_scan.py', 'header_inventory.py',
                  'header_lexical_inventory.py', 'header_macro_policy.py', 'header_noinline.py',
                  'header_qualified.py', 'header_trusted.py', 'shadow_types.py'}


class Ledger:
    def __init__(self, c_names):
        self.c_names = frozenset(c_names)

    def ledger_oid(self, base, optional=False):
        return 'ledger'

    def base_ledger(self, oid):
        return SimpleNamespace(c_linkage=self.c_names)


def run_g3(files, c_names=()):
    """G3 findings for {path: (old text or None, new text)}."""
    ledger = Ledger(c_names)
    ctx = SimpleNamespace(policy=POLICY, base='base', repo=ledger, index=ledger, edits={})
    for path, (old, new) in files.items():
        ctx.edits[path] = Edit(path, Source(old or '', raw_strings=False), Source(new, raw_strings=False),
                               old is not None, True, new.encode('utf-8'))
    return sorted(set(g3(ctx)))


def added(new, path=SEED, old='', c_names=()):
    return run_g3({path: (old, new)}, c_names)


def module_imports(path):
    tree = ast.parse(path.read_text(encoding='utf-8'), str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (alias.name.split('.')[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            yield node.module.split('.')[0]


def resolve(name, importer):
    for directory in (importer.parent, *SEARCH):
        candidate = directory / f'{name}.py'
        if candidate.is_file():
            return candidate
    return None


def import_closure(roots):
    seen, work, names = set(), list(roots), set()
    while work:
        path = work.pop()
        if path in seen:
            continue
        seen.add(path)
        for name in module_imports(path):
            names.add(name)
            found = resolve(name, path)
            if found is not None:
                work.append(found)
    return seen, names


class PolicySeal(unittest.TestCase):
    def test_header_producer_closure_is_sealed_by_the_policy_digest(self):
        closure, names = import_closure(PRODUCERS)
        gates = {path.name for path in closure if path.parent == HERE}
        self.assertGreaterEqual(gates, HEADER_MODULES | {'cpp.py', 'gate.py', 'rules.py', 'definitions.py',
                                                         'git_objects.py', 'ratchets.py', 'void_abi.py'})
        self.assertLessEqual(gates, set(POLICY_FILES))
        self.assertLessEqual(HEADER_MODULES, set(POLICY_FILES))
        # rules.py reads the generated SDK table, so the digest covers it; the generator only writes it.
        self.assertEqual(rules.SDK_TABLE.name, 'sdk_control_macros.json')
        self.assertIn('sdk_control_macros.json', POLICY_FILES)
        self.assertNotIn('gen_sdk_control_macros.py', POLICY_FILES)
        self.assertEqual(len(POLICY_FILES), len(set(POLICY_FILES)))
        # No hosted producer reaches the unsealed local checker.
        local = {path.stem for path in (ROOT / 'tools/local_check').glob('*.py')}
        self.assertFalse({path for path in closure if 'local_check' in path.parts})
        self.assertFalse(local & {name for name in names if not any(
            (directory / f'{name}.py').is_file() for directory in SEARCH)})
        self.assertFalse([path for path in closure if 'local_check' in path.read_text(encoding='utf-8')])

    def test_every_transitive_leaf_omission_is_detected(self):
        closure, _ = import_closure(PRODUCERS)
        gates = {path.name for path in closure if path.parent == HERE}
        # Reached only through another header module, never imported by a producer directly.
        direct = {resolve(name, producer).name for producer in PRODUCERS for name in module_imports(producer)
                  if resolve(name, producer) is not None and resolve(name, producer).parent == HERE}
        self.assertTrue({'header_inline_context.py', 'shadow_types.py', 'void_abi.py'} <= gates - direct)
        for leaf in sorted(gates):
            with self.subTest(leaf=leaf):
                self.assertEqual(gates - (set(POLICY_FILES) - {leaf}), {leaf})

    def test_cpp_stays_the_checker_shared_gate(self):
        tree = ast.parse((ROOT / 'tools/judge/checker_identity.py').read_text(encoding='utf-8'))
        shared = next(node.value for node in tree.body if isinstance(node, ast.Assign)
                      and any(getattr(target, 'id', None) == 'SHARED_GATES' for target in node.targets))
        self.assertEqual(ast.literal_eval(shared), ['cpp.py'])
        self.assertIn('cpp.py', POLICY_FILES)

    def test_policy_digest_covers_the_sdk_table(self):
        with TemporaryDirectory() as scratch:
            tools = Path(scratch)
            for name in POLICY_FILES:
                shutil.copyfile(HERE / name, tools / name)
            env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}
            probe = [sys.executable, '-B', '-c',
                     'import gate, pathlib; print(gate.policy_digest(pathlib.Path("config.json")))']
            before = subprocess.run(probe, cwd=tools, env=env, check=True, capture_output=True, text=True).stdout
            table = json.loads((tools / 'sdk_control_macros.json').read_text(encoding='utf-8'))
            table['sdk_delimiter_macros'] = table['sdk_delimiter_macros'][1:]
            (tools / 'sdk_control_macros.json').write_text(gen.encode(table), encoding='utf-8')
            after = subprocess.run(probe, cwd=tools, env=env, check=True, capture_output=True, text=True).stdout
        self.assertNotEqual(before, after)


class LexerSeal(unittest.TestCase):
    def test_every_gate_source_call_disables_raw_strings(self):
        calls, omissions = 0, []
        for path in sorted(HERE.glob('*.py')):
            if path.name.startswith('test_'):
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
                if isinstance(node, ast.Call) and (getattr(node.func, 'id', None) == 'Source'
                                                   or getattr(node.func, 'attr', None) == 'Source'):
                    calls += 1
                    if not any(k.arg == 'raw_strings' and isinstance(k.value, ast.Constant)
                               and k.value.value is False for k in node.keywords):
                        omissions.append(f'{path.name}:{node.lineno}')
        self.assertGreaterEqual(calls, 19)
        self.assertEqual(omissions, [])

    def test_logical_directives_follow_translation_phase_three(self):
        joined = Source('#/*\n*/pragma optimize("", off)\nint x;\n', raw_strings=False)
        self.assertEqual(rules._logical_directives(joined), ((0, 8),))
        self.assertEqual(tuple(joined.directives()), rules._logical_directives(joined))
        self.assertNotEqual(rules._lexical_directives(joined), rules._logical_directives(joined))
        leading = Source('/*\n*/ #pragma once\nint x;\n', raw_strings=False)
        self.assertEqual(rules._logical_directives(leading), tuple(leading.directives()))
        self.assertEqual(leading.tokens[0].line, 2)
        inline = Source('int x; /*\n*/ #pragma once\n', raw_strings=False)
        self.assertEqual(rules._logical_directives(inline), ())


class SdkTable(unittest.TestCase):
    def test_table_shape_and_named_members(self):
        table = json.loads((HERE / 'sdk_control_macros.json').read_text(encoding='utf-8'))
        self.assertEqual(table['schema'], rules.SDK_SCHEMA)
        self.assertEqual(set(table['roots']), {'vc71', 'psdk', 'dxsdk', 'stlport46', 'upstream'})
        for key in rules.SDK_KEYS:
            self.assertEqual(table[key], sorted(set(table[key])), key)
        control = set(table['control_keyword_macros'])
        self.assertTrue({
            'DEFAULT_UNREACHABLE', '_EXTERN_C', '_C_LIB_DECL', 'ExternC', 'EXTERN_C', 'EXTERNCDECL', 'STDAPI',
            'STRSAFEAPI', 'SHSTDAPI', 'LWSTDAPI', 'LOADPERF_FUNCTION', 'INTERNETAPI', 'WINOLEAPI',
            'DECLSPEC_NOVTABLE', 'OLEDBDECLSPEC', 'MSDASQLDECLSPEC', '__nothrow', '_MM_ALIGN16', 'D3DX_ALIGN16',
            '_TLS_QUAL', 'MIDL_INTERFACE', 'DEFINE_GUIDEX', 'DEFINE_NAME', 'EXTERN_GUID', 'DLLEXPORT', 'DLLEXP',
            'PFEXPORT', 'EXPORTAPI', 'DLLIMPORT', 'CLASS_IMPORT_EXPORT', '_CRTIMP2', '_CrtDbgBreak', 'ZEXTERN',
            'ZEXPORT', '_STLP_CLASS_DECLSPEC'} <= control)
        self.assertEqual(set(table['force_inline_macros']), {'FORCEINLINE', 'D3DXINLINE'})
        paste = set(table['paste_stringize_macros'])
        self.assertTrue({'_T', '_TEXT', '__T', '__TEXT', 'TEXT', 'OLESTR', 'SEC_TEXT', '__rpc_macro_expand',
                         '__rpc_macro_expand2', 'SPECSTRINGIZE', 'MAKE_ENUM', 'MAPIMETHOD_DECLARE',
                         '__WORKAROUND_RENAME', 'DUMMYUNIONNAMEN'} <= paste)
        self.assertFalse({'map', 'vector', 'list', 'assert', 'Assert', 'NULL'} & (paste | control))
        delimiters = set(table['sdk_delimiter_macros'])
        self.assertTrue({'va_dcl', 'INDETERMINATE_LATENCY', 'strcpy', 'DebugBreak', '__DFL_TMPL_ARG',
                         '__DFL_TYPE_ARG'} <= delimiters)
        self.assertGreater(len(delimiters), 2000)

    def test_every_sdk_control_macro_is_a_pasted_control(self):
        self.assertLessEqual(rules.ALL_SDK_CONTROL_MACROS, set(rules.PASTED_CONTROLS))
        self.assertLessEqual(rules.BANNED_MACRO_NAMES | rules.KEYWORD_SPELLINGS | rules.DECO | rules.ASM
                             | rules.EMIT | rules.ALIAS | {'extern'}, set(rules.PASTED_CONTROLS))
        self.assertEqual(len(rules.DECLSPEC_SPECIFIER_NAMES), 19)
        self.assertEqual(len(rules.PRAGMA_MACRO_NAMES), 25)

    def test_generator_pool_and_rules_share_their_name_sets(self):
        self.assertEqual(set(gen.DECLSPEC_SPECIFIER_NAMES), rules.DECLSPEC_SPECIFIER_NAMES)
        self.assertEqual(set(gen.PRAGMA_MACRO_NAMES), rules.PRAGMA_MACRO_NAMES)
        self.assertEqual(pool_protocol.DECLSPEC_SPECIFIER_NAMES, rules.DECLSPEC_SPECIFIER_NAMES)
        self.assertEqual(pool_protocol.PRAGMA_MACRO_NAMES, rules.PRAGMA_MACRO_NAMES)
        self.assertLessEqual(rules.KEYWORD_SPELLINGS - {'_forceinline'}, pool_protocol.BANNED_KEYWORDS | {'_forceinline'})
        self.assertNotIn('__forceinline', pool_protocol.BANNED_KEYWORDS)
        self.assertIn('_forceinline', pool_protocol.BANNED_KEYWORDS)
        self.assertLessEqual(set(gen.STATIC_TARGETS) - {'extern'}, set(rules.PASTED_CONTROLS))

    def test_generator_classifies_each_part(self):
        header = ('#define EXTERN_C extern "C"\n#define STDAPI EXTERN_C long\n#define __T(x) L ## x\n'
                  '#define TEXT(q) __T(q)\n#define MYT TEXT\n#define WRAP(x) TEXT("a")\n#define STR(x) #x\n'
                  '#define ASSERT(e) ((e) || (fail(#e), 0))\n#define LWSTDAPI_(t) EXTERN_C t\n#define SEMI ;\n'
                  '#define CALLS_SEMI SEMI x\n#define PAIR(a, b) a, b\n#define FORCEINLINE __forceinline\n'
                  '#define __WORKAROUND_RENAME(X) __##X\n#define map __WORKAROUND_RENAME(map)\n'
                  '#define DBG() __asm { int 3 }\n#define OPEN (\n#define BALANCED(a) f((a), "x;y")\n')
        control, force, paste, delimiters = gen.classify(list(gen.macro_definitions(header)))
        self.assertTrue({'EXTERN_C', 'STDAPI', 'LWSTDAPI_', 'DBG'} <= control)
        self.assertEqual(force, {'FORCEINLINE'})
        self.assertTrue({'__T', 'TEXT', 'MYT', 'STR', '__WORKAROUND_RENAME'} <= paste)
        self.assertFalse({'WRAP', 'ASSERT', 'map'} & paste)
        self.assertTrue({'SEMI', 'CALLS_SEMI', 'PAIR', 'DBG', 'OPEN'} <= delimiters)
        self.assertNotIn('BALANCED', delimiters)

    @unittest.skipUnless(gen.config_path().is_file(), 'needs the verified VC++ 7.1 toolchain roots')
    def test_regenerated_table_is_identical(self):
        roots = gen.sdk_roots(gen.config_path())
        if not all(path.is_dir() for path in roots.values()):
            self.skipTest('the recorded SDK roots are not present')
        if subprocess.run(['git', '-C', str(ROOT), 'rev-parse', '--git-dir'], capture_output=True).returncode:
            self.skipTest('include/upstream/ is read from the Git index, which is not readable here')
        self.assertEqual(gen.encode(gen.generate(roots)), (HERE / 'sdk_control_macros.json').read_text(encoding='utf-8'))


def kinds(text, path=SEED, c_names=frozenset()):
    return [kind for _, _, kind, _ in forbidden(Source(text, raw_strings=False), POLICY, path, c_names)]


class Repros(unittest.TestCase):
    """Every adversarial spelling is refused; ordinary and unchanged code is not."""

    def assert_refused(self, text, path=SEED, c_names=(), expect=None):
        findings = added(text, path, c_names=c_names)
        self.assertTrue(findings, text)
        self.assertTrue(all(f.rule == 'G3' for f in findings), findings)
        if expect:
            self.assertTrue(any(expect in f.message for f in findings), findings)
        return findings

    def test_declspec_operands(self):
        for text in ('struct __declspec(uuid(G1)) IThing;\n', '__declspec(MY_SPEC) int value;\n',
                     '__declspec(noreturn(1)) void stop();\n', '__declspec(selectany) int value;\n',
                     '__declspec(uuid("a") extra) struct S;\n', '__declspec(uuid(L"a")) struct S;\n'):
            with self.subTest(text=text):
                self.assert_refused(text, expect='__declspec specifier')
                self.assertEqual(pool_protocol.compiler_source_problem(text.encode())[0], 'source-construct')
        # The blob wall keeps the spellings the tree already has; the path-aware gate holds new ones.
        self.assert_refused('_declspec(noinline) void slow();\n', expect='__declspec specifier')
        self.assertIsNone(pool_protocol.compiler_source_problem(b'_declspec(noinline) void slow();\n'))
        for text in ('__declspec(noreturn) void stop();\n',
                     'struct __declspec(uuid("ee883b17-0778-4b18-a12b-e44c0d298412")) IThing;\n'):
            with self.subTest(text=text):
                self.assertEqual(added(text), [])
                self.assertIsNone(pool_protocol.compiler_source_problem(text.encode()))
        for text in ('__declspec(dllimport) int f();\n', '__declspec(nothrow) int f();\n',
                     'class __declspec(dllexport) C {};\n', '__declspec(noinline) void f();\n'):
            with self.subTest(pool=text):
                self.assertIsNone(pool_protocol.compiler_source_problem(text.encode()))
        self.assertEqual(pool_protocol.compiler_source_problem(b'__declspec(thread) int t;\n')[0],
                         'source-construct')

    def test_declspec_directive_breakout_and_bare_spellings(self):
        for name in ('naked', 'noinline', 'dllimport'):
            text = f'__declspec(\n#if 0\n(\n#endif\n{name}) void f();\n'
            with self.subTest(name=name):
                self.assert_refused(text, expect='unbalanced compiler attribute')
                self.assertEqual(pool_protocol.compiler_source_problem(text.encode())[0], 'source-construct')
        for text in ('#define DS __declspec\nDS(naked) void f();\n', '#define P __pragma\n',
                     '__declspec(dllimport\n'):
            with self.subTest(text=text):
                self.assert_refused(text)
                self.assertEqual(pool_protocol.compiler_source_problem(text.encode())[0],
                                 'source-construct' if 'pragma' not in text else 'source-inline-pragma')

    def test_keyword_spellings(self):
        for text in ('void f() { _assume(0); }\n', '_forceinline void f();\n', 'class _single_inheritance A;\n',
                     'class __virtual_inheritance B;\n', '__if_exists(T) { int x; }\n', 'int __identifier(x);\n',
                     'void f() { __assume(0); }\n'):
            with self.subTest(text=text):
                self.assert_refused(text)
                self.assertEqual(pool_protocol.compiler_source_problem(text.encode())[0], 'source-construct')
        self.assertIsNone(pool_protocol.compiler_source_problem(b'__forceinline int f() { return 0; }\n'))

    def test_macro_names_of_specifiers_and_pragmas(self):
        for name in sorted(rules.BANNED_MACRO_NAMES):
            with self.subTest(name=name):
                self.assert_refused(f'#define {name} x\n', expect='compiler control')
                self.assertEqual(pool_protocol.compiler_source_problem(f'#undef {name}\n'.encode())[0],
                                 'source-directive')
        self.assert_refused('#define once optimize("", off)\n#pragma once\n')

    def test_sdk_control_and_paste_macros_as_bare_identifiers(self):
        for text in ('_MESG(TEXT)(WSTDAPI_)(int) evil(void);\n', 'IF_WIN32(TEXT)(WSTDAPI_)(int) evil(void);\n',
                     'APPLY(TEXT, WSTDAPI_)(int) evil(void);\n', 'APPLY(_T, WSTDAPI_)(int) evil(void);\n',
                     'ID(TEXT)(WSTDAPI_)(int) evil(void);\n', 'TEXT(WSTDAPI_)(int) evil(void);\n',
                     '#define _SHLWAPI_\nTEXT(WSTDAPI_)(int) evil(void);\n', 'TEXT(OADPERF_FUNCTION) evil(void);\n',
                     '#define MYT TEXT\n', '__rpc_macro_expand2(a, b)\n', 'SPECSTRINGIZE(C) void evil(void);\n',
                     'ZEXTERN int evil(void);\n', 'OLEDBDECLSPEC int evil;\n', 'EXTERNCDECL void evil(void);\n',
                     'PFEXPORT void evil(void);\n', 'void f() { _CrtDbgBreak(); }\n',
                     'void f() { DEFAULT_UNREACHABLE; }\n', '_EXTERN_C void evil(void);\n',
                     '_C_LIB_DECL void evil(void);\n', 'D3DX_ALIGN16 struct S {};\n', 'Foo::TEXT(x);\n'):
            with self.subTest(text=text):
                self.assert_refused(text, expect='SDK control macro')
        for text in ('int access = File::READ | File::TEXT;\n', 'std::map<int, int> m;\nstd::vector<int> v;\n'
                     'std::list<int> l;\nvoid f(int x) { assert(x); }\n'):
            with self.subTest(text=text):
                self.assertEqual(added(text), [])

    def test_unchanged_text_users_stay_open_to_unrelated_edits(self):
        for path in ('include/Common/File.h', 'src/Code/GameEngine/Source/Common/System/File.cpp',
                     'src/Code/GameEngine/Source/Common/System/LocalFile.cpp',
                     'src/Code/GameEngine/Source/GameNetwork/GameSpy/LadderDefs.cpp'):
            old = (ROOT / path).read_text(encoding='utf-8').replace('\r\n', '\n')
            with self.subTest(path=path):
                self.assertEqual(run_g3({path: (old, old + '// unrelated note\n')}), [])
        old = (ROOT / 'src/Code/GameEngine/Source/Common/System/File.cpp').read_text(encoding='utf-8')
        old = old.replace('\r\n', '\n')
        findings = run_g3({'src/Code/GameEngine/Source/Common/System/File.cpp':
                           (old, old + 'static int more = TEXT;\n')})
        self.assertEqual([f.message for f in findings], ['Added SDK control macro.'])

    def test_pasting_that_forms_sdk_controls(self):
        for text in ('#define A(x) _MM_ ## x\n', '#define B(x) DECLSPEC_ ## x\n', '#define C(x) _Crt ## x\n',
                     '#define D(x) u ## x\n'):
            with self.subTest(text=text):
                self.assert_refused(text, expect='token pasting')

    def test_linkage_specifications(self):
        for text in ('extern FAR "C" void evil(void);\n', 'extern "\\103" void evil(void);\n',
                     'extern "\\x43" void evil(void);\n', 'extern "" "C" void evil(void);\n',
                     '#define LANG\nextern LANG { void evil(void); }\n',
                     'extern "C" void (__cdecl evil(int free)) {}\n', 'extern "C" f() { typedef int T; }\n',
                     'extern "C" typedef struct S { friend void evil(void); } S;\n',
                     'extern "C" typedef va_dcl void evil(void);\n',
                     'extern "C" int AIL_3D_room_type = INDETERMINATE_LATENCY void evil(void) {}\n',
                     'extern "C" char *strcpy(char *, const char *);\n', 'extern "C" void DebugBreak();\n',
                     'extern "C" int __DFL_TMPL_ARG(x) evil(void);\n',
                     'extern "C" int __DFL_TYPE_ARG(x) evil(void);\n',
                     '#define SEMI ;\n#define BODY {\nextern "C" typedef int T SEMI void evil(void) BODY }\n',
                     '#define SEP ,\n#define SEMI ;\n#define LBRACE {\n#define EXTRA\n'
                     'extern "C" int AIL_3D_room_type SEP evil(void) SEMI\n',
                     'extern "C" void evil() {\n#if 0\n{\n#endif\n}\n',
                     'extern "C" { void AIL_3D_room_type() {\n#if 0\n}\n#endif\n} void evil() {}\n'
                     '#if 0\n{\n#endif\n}\n',
                     'extern "C" void AIL_3D_room_type\n#define DUMMY\n(void), evil(void);\n',
                     'extern "C" int AIL_3D_room_type = { 42 }, evil(void);\n',
                     'extern "C" union AIL_3D_room_type { int x; } evil = { 42 };\n',
                     'typedef int AIL_3D_room_type;\nextern "C" volatile AIL_3D_room_type (evil);\n',
                     'typedef int AIL_3D_room_type;\nextern "C" int AIL_3D_room_type;\n',
                     'extern "C" void __cdecl free(void *p) { }\n'):
            with self.subTest(text=text):
                self.assert_refused(text, c_names={'AIL_3D_room_type'})

    def test_linkage_macros_and_ledger_names(self):
        self.assert_refused('#define AIL_3D_room_type my_hacked_c_func\n', c_names={'AIL_3D_room_type'},
                            expect='C ledger name')
        self.assert_refused('#define C_VOID "" "C" void\n', expect='linkage specification')
        self.assert_refused('#define EXT extern\n', expect='linkage specification')
        self.assertEqual(added('extern "C" void AIL_3D_room_type(void);\n', c_names={'AIL_3D_room_type'}), [])
        self.assertEqual(added('extern "C++" void helper(void);\nextern int ordinary;\n'), [])
        self.assertEqual(added('extern struct { int x; } shared;\n'), [])

    def test_cplusplus_guards_belong_to_headers(self):
        guard = '#ifdef __cplusplus\nextern "C" {\n#endif\nint codec_is(const void *data);\n#ifdef __cplusplus\n}\n#endif\n'
        self.assertEqual(added(guard, 'include/codec.h', c_names={'codec_is'}), [])
        self.assert_refused(guard, 'include/codec.h', expect='C linkage')
        # A source file is never a C header: its guard exempts nothing.
        self.assert_refused(guard, SEED, expect='C linkage')
        old = guard.replace('int codec_is', 'int codec_old(void);\nint codec_is')
        self.assertEqual(run_g3({'include/codec.h': (old, old + 'struct After;\n')}), [])

    def test_codex_gcall_stays_a_calling_convention(self):
        path = 'include/Compression/codex.h'
        old = (ROOT / path).read_text(encoding='utf-8').replace('\r\n', '\n')
        self.assertEqual(run_g3({path: (old, old + '// note\n')}), [])
        source = ('#define GCALL __stdcall\nextern "C" int GCALL REF_decode(void *dest, const void *s, int *len);\n')
        self.assertEqual(added(source, c_names={'REF_decode'}), [])
        self.assert_refused('#define GCALL __stdcall\n#define HIDE\nextern "C" int GCALL HIDE REF_decode(void);\n',
                            c_names={'REF_decode'})

    def test_lexer_splices_and_directives(self):
        for text in ('// note \\ \nint hidden;\n', 'int x; \\\t\nint y;\n', '// note ??/ \nint hidden;\n'):
            with self.subTest(text=text):
                self.assert_refused(text, expect='line splice')
        # VC++ 7.1 does not splice a backslash before blanks, so the intake wall reads the
        # next line as the compiler does (ci/managed-check/tests/test_intake_dependencies.py).
        self.assertIsNone(pool_protocol.compiler_source_problem(b'// note \\ \nint hidden;\n'))
        self.assertEqual(pool_protocol.compiler_source_problem(b'// note \\ \n#pragma optimize("", off)\n'),
                         ('source-pragma', 2))
        self.assertEqual(pool_protocol.compiler_source_problem(b'// note \\\t\n#include "C:/evil.h"\n'),
                         ('source-include', 2))
        self.assertEqual(pool_protocol.compiler_source_problem(b'// note ??/ \nint hidden;\n')[0],
                         'source-alternate-directive')
        self.assert_refused('// note \\\nint hidden;\n', expect='continued onto the next line')
        self.assert_refused('#/*\n*/pragma optimize("", off)\n', expect='multi-line comment')
        self.assertEqual(pool_protocol.compiler_source_problem(b'#/*\n*/pragma optimize("", off)\n'),
                         ('source-alternate-directive', 2))
        self.assert_refused('/*\n*/ #pragma optimize("", off)\n', expect='optimization pragma')
        self.assertEqual(pool_protocol.compiler_source_problem(b'/*\n*/ #pragma optimize("", off)\n'),
                         ('source-pragma', 2))
        self.assertEqual(added('/*\n*/ #pragma once\nint x;\n', 'include/A.h'), [])
        self.assertIsNone(pool_protocol.compiler_source_problem(b'/*\n*/ #pragma once\nint x;\n'))

    def test_apt_assert_is_scoped_to_apt_units(self):
        include = '#include "Apt/Assert.h"\nvoid f() { APT_ASSERT_BREAK(); }\n'
        findings = self.assert_refused(include)
        self.assertEqual(len(findings), 2)
        self.assert_refused('void f() { APT_ASSERT_BREAK(); }\n', expect='Apt assertion break')
        for path in ('src/Code/Libraries/Source/Apt/AptValue.cpp', 'include/Apt/AptCharacter.h',
                     *sorted(rules.APT_UNPLACED)):
            with self.subTest(path=path):
                self.assertEqual(added(include, path), [])

    def test_other_preprocessor_inputs(self):
        for text, expect in (('#include HEADER\n', 'computed include'), ('#import "x.tlb"\n', 'non-standard'),
                             ('#ifdef __GNUC__\n#endif\n', 'foreign compiler'),
                             ('#if defined(__clang__)\n#endif\n', 'foreign compiler'),
                             ('#define GOOD m_unk0x18\n', 'address-shaped'), ('#define GOOD rva00401000\n', 'address-shaped'),
                             ('#include "Draft/_STL/ios_base.h"\n', 'Draft library stand-in'),
                             ('#include <Draft/Gdiplus/Bitmap.h>\n', 'Draft library stand-in'),
                             ('#include "Draft/_SgI/stdio_istreambuf.h"\n', 'Draft library stand-in')):
            with self.subTest(text=text):
                self.assert_refused(text, expect=expect)
        old = '#ifndef _STLP_OWN\n#define _STLP_OWN\n#endif\n'
        self.assertTrue(added(old, SEED))
        self.assertEqual(added(old, 'include/Own.h'), [])

    def test_moved_unchanged_declspec_stays_net_zero(self):
        path = 'src/Code/GameEngine/Source/GameNetwork/GameSpy/PeerDefs.cpp'
        old = (ROOT / path).read_text(encoding='utf-8').replace('\r\n', '\n')
        line = 'extern "C" __declspec(dllimport) unsigned long __stdcall GetTickCount(void);\n'
        self.assertIn(line, old)
        moved = old.replace(line, '') + line
        specifier = [f for f in run_g3({path: (old, moved)}) if 'specifier' in f.message]
        self.assertEqual(specifier, [])
        increased = run_g3({path: (old, old + '__declspec(dllimport) int more(void);\n')})
        self.assertTrue(any('__declspec specifier' in f.message for f in increased))
        for unrelated in ('src/Code/GameEngine/Source/GameNetwork/GameSpy/PeerDefs.cpp', 'include/Common/SystemTime.h',
                          'src/Code/GameEngine/Source/GameLogic/SkirmishAI/SkirmishAI.cpp',
                          'include/Common/ModelConditionMask.h', 'include/WW3D2/DX8WebBrowser.h',
                          'include/sys_util/Synchronization.h',
                          'src/Code/GameEngine/Source/GameLogic/Object/Update/AIUpdate.cpp'):
            text = (ROOT / unrelated).read_text(encoding='utf-8').replace('\r\n', '\n')
            with self.subTest(unrelated=unrelated):
                self.assertEqual(run_g3({unrelated: (text, text + '// unrelated note\n')}), [])

    def test_known_counts_of_existing_spellings(self):
        source = Source('__declspec(noinline) void a();\n__declspec(noinline) void b();\n', raw_strings=False)
        counted = Counter(kind for _, _, kind, _ in forbidden(source, POLICY, SEED))
        self.assertEqual(counted['unapproved __declspec specifier'], 2)

    def test_adding_non_ledger_c_function_inside_existing_header_cplusplus_guard_is_refused(self):
        path = 'include/ExistingGuard.h'
        base = '#ifdef __cplusplus\nextern "C" {\n#endif\nvoid legacy_proto(void);\n#ifdef __cplusplus\n}\n#endif\n'
        benign = base + '// unrelated note\n'
        self.assertEqual(run_g3({path: (base, benign)}), [])
        injected = base.replace('void legacy_proto(void);\n',
                                'void legacy_proto(void);\nvoid evil_injected_c(void) {}\n')
        findings = run_g3({path: (base, injected)})
        self.assertTrue(any('C linkage' in f.message for f in findings), findings)

    def test_linkage_function_like_identity_macros_and_parenthesized_declarators(self):
        for text in (
            '#define M(__cdecl) __cdecl\nextern M("C") void evil_c_func(void) {}\n',
            '#define M(__cdecl) __cdecl\nextern M("C") { void evil_c_block(void) {} }\n',
            'extern _STLP_SIMPLE_TYPE("C") void evil_stlp(void) {}\n',
            'extern _STLP_SIMPLE_TYPE("C") { void evil_stlp_blk(void) {} }\n',
            'extern _MESG("C") void evil_mesg(void) {}\n',
            'extern OF("C") void evil_of(void) {}\n',
            'extern IN _STLP_SIMPLE_TYPE("C") void evil_prefixed(void) {}\n',
            'extern IN _STLP_SIMPLE_TYPE("C") { void evil_prefixed_blk(void) {} }\n',
            '#define MKSTR(x) #x\n#define LINKAGE MKSTR(C)\nextern _STLP_INLINE_LOOP LINKAGE int evil_stlp_prefix(int a) { return a + 3; }\n',
            '#define MKSTR(x) #x\n#define LINKAGE MKSTR(C)\nextern IN LINKAGE { int evil_blk_fn(int a) { return a + 7; } }\n',
            '#define MKSTR(x) #x\n#define LINKAGE MKSTR(C)\nextern IN LINKAGE { typedef int t; }\n',
            '#define MKSTR(x) #x\n#define LINKAGE MKSTR(C)\nextern LINKAGE void evil_zero_inc(void) {}\n',
            '#define MKSTR(x) #x\n#define LINKAGE MKSTR(C)\nextern LINKAGE int evil_zero_inc_eof(int a, int b);\n',
            '#define MKSTR(x) #x\n#define LINKAGE MKSTR(C)\nextern LINKAGE {}\n',
            'extern "C" AIL_3D_room_type (evil_paren_fn)(void) {}\n',
            'extern "C" const AIL_3D_room_type (evil_const_paren_fn)(void) {}\n',
            'extern "C" AIL_3D_room_type (evil_paren_var);\n',
            'extern "C" NS::AIL_3D_room_type (evil_ns_paren_var) = 0;\n',
            'extern __declspec(noreturn) "C" { void evil_ds_blk(void) {} }\n',
            'extern __declspec(noreturn) "C" int evil_ds_var;\n',
            'extern __declspec(uuid("00000000-0000-0000-0000-000000000000")) "C" { void evil_uuid_blk(void) {} }\n',
            '#define MKSTR(x) #x\n#define LINKAGE MKSTR(C)\nextern __declspec(noreturn) LINKAGE int evil_macro_ds(int a) { return a; }\n',
        ):
            with self.subTest(text=text):
                self.assert_refused(text, c_names={'AIL_3D_room_type'}, expect='C linkage')
        # Header-EOF variant with zero #includes must also refuse in a header file.
        self.assert_refused('#define MKSTR(x) #x\n#define LINKAGE MKSTR(C)\nextern LINKAGE int evil_hdr_eof(int a, int b);\n',
                            'include/Common/Probe.h', c_names={'AIL_3D_room_type'}, expect='C linkage')
        # Normal extern declarations with default string args, array bounds, or function pointers remain allowed.
        for ok in (
            'extern int normal_decl(const char *s = "hi");\n',
            '#define FILTER_TABLE_SIZE 64\nextern float filtertable[FILTER_TABLE_SIZE];\n',
            'extern void (__cdecl *g_pfnCallback)(int);\n',
            'extern ShaderClass (MeshMatDescClass::*const GetSingleShaderMember)(void);\n',
            'extern "C" void (*AIL_3D_room_type)(int);\n',
        ):
            with self.subTest(ok=ok):
                self.assertEqual(added(ok, c_names={'AIL_3D_room_type'}), [])

    def test_enclosing_macro_parameter_shadowing_on_declspec_and_pragma(self):
        for text in (
            '#define X(noreturn) __declspec(noreturn)\nX(naked) void f() {}\n',
            '#define X(uuid) __declspec(uuid("00000000-0000-0000-0000-000000000000"))\n',
            '#define X(a) __declspec(no##a)\n',
        ):
            with self.subTest(text=text):
                self.assert_refused(text, expect='__declspec')
                self.assertEqual(pool_protocol.compiler_source_problem(text.encode('ascii'))[0], 'source-construct')
        pragma_shadow = '#define P(warning) __pragma(warning)\nP(optimize("", off)) int f(int a) { return a + 1; }\n'
        self.assert_refused(pragma_shadow, expect='pragma')
        self.assertEqual(pool_protocol.compiler_source_problem(pragma_shadow.encode('ascii'))[0], 'source-inline-pragma')


if __name__ == '__main__':
    unittest.main()
