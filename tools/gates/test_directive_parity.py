"""G2 parity: every compiler directive the build driver reads is a protected G2 directive."""

import json
from pathlib import Path
import re
import unittest

from cpp import Source
from rules import Edit, Policy, changed_compiler_controls


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CONFIG = json.loads((HERE / 'config.json').read_text(encoding='utf-8'))
# Every module of the judge and the runner build driver that reads a `// ...` line of a source file.
READERS = ('tools/judge/compiler_support.py', 'tools/judge/bin/judge.py', 'tools/judge/emission_policy.py',
           'tools/judge/upstream_proof.py', 'tools/judge/runner-tools/build.py',
           'tools/judge/runner-tools/stlport_overlay.py')
MARKER_CALL = re.compile(r"""marker\(\s*\w+\s*,\s*['"]([A-Za-z0-9_]+)['"]\s*\)""")
MARKER_LOOP = re.compile(r"""marker\(\s*\w+\s*,\s*(\w+)\s*\)\s*for\s+(\w+)\s+in\s+\(([^)]*)\)""")
ANCHORED = re.compile(r"""r?(['"])(\^//[^'"]*?|\\A//[^'"]*?)\1""")
PREFIX = re.compile(r"""startswith\(\s*['"](// [^'"]+)['"]\s*\)""")
EXPECTED = {'cl', 'cl-profile', 'cl-arch', 'cl-runtime', 'stlport46', 'stlport', 'msvcstl', 'bfmealloc_alloconly',
            'dxsdk', 'psdk', 'platformsdk'}


def sample(pattern):
    """A shortest physical line the reader's anchored pattern accepts."""
    text = pattern.removeprefix('^').removeprefix('\\A')
    text = text.split('\\n', 1)[0].removesuffix('$')
    text = text.replace('[ \\t]+', ' ').replace('[ \\t]*', '').replace('\\', '')
    text = re.sub(r'\([^)]*\)', 'x', text)
    text = re.sub(r'\[[^\]]*\][*+]?', '', text)
    return text


def driver_lines():
    """(reader path, directive name, sample line) for every directive the build driver reads."""
    found = []
    for name in READERS:
        text = (ROOT / name).read_text(encoding='utf-8')
        markers = MARKER_CALL.findall(text)
        for argument, variable, names in MARKER_LOOP.findall(text):
            if argument == variable:
                markers.extend(re.findall(r"""['"]([A-Za-z0-9_]+)['"]""", names))
        for marker in markers:
            found.append((name, marker, f'// {marker}'))
        for _, pattern in ANCHORED.findall(text):
            line = sample(pattern)
            if line == '// ':
                # compiler_support.marker()'s own template; its names are the marker() calls.
                continue
            if pattern.startswith('^// ') and re.search(pattern, line, re.M) is None:
                raise AssertionError(f'{name}: sample {line!r} does not satisfy {pattern!r}')
            found.append((name, line[3:].split(':', 1)[0].split()[0].rstrip(':'), line))
        for prefix in PREFIX.findall(text):
            found.append((name, prefix[3:].split(':', 1)[0], prefix + ' /O2'))
    # compiler_support.marker() builds `^// NAME[ \t]*$` for each name above.
    return found


class DirectiveParity(unittest.TestCase):
    def test_every_build_driver_directive_is_a_protected_g2_directive(self):
        pattern = re.compile(CONFIG['compiler_directive_pattern'])
        lines = driver_lines()
        self.assertGreaterEqual({name for _, name, _ in lines}, EXPECTED)
        for reader, name, line in lines:
            with self.subTest(reader=reader, line=line):
                self.assertIsNotNone(pattern.fullmatch(line), f'{line!r} ({name}) is read by {reader}')
                # The readers accept trailing blanks after every directive.
                self.assertIsNotNone(pattern.fullmatch(line + ' \t'), f'{line!r} with trailing blanks')

    def test_build_driver_stlport_substring_has_a_g2_mention_rule(self):
        build = (ROOT / 'tools/judge/runner-tools/build.py').read_text(encoding='utf-8')
        rules = (HERE / 'rules.py').read_text(encoding='utf-8')
        self.assertIn('return "// stlport" in head', build)
        self.assertIn('"// stlport" in text', rules)

    def compiler_findings(self, path, old, new):
        edit = Edit(path, Source(old, raw_strings=False), Source(new, raw_strings=False), True, True,
                    new.encode('utf-8'))
        return list(changed_compiler_controls(edit, Policy(CONFIG)))

    def test_runtime_and_future_cl_directives_are_locked(self):
        for line in ('// cl-runtime: static', '// cl-arch: x87', '// cl-profile: upstream', '// cl-anything: /Oy'):
            with self.subTest(line=line):
                finding, = self.compiler_findings('src/a.cpp', 'int x;\n', line + '\nint x;\n')
                self.assertEqual(finding.rule, 'G2')
                finding, = self.compiler_findings('src/a.cpp', line + '\nint x;\n', 'int x;\n')
                self.assertIn('removed', finding.message)

    def test_sdk_opt_in_must_be_a_standalone_line_before_code(self):
        for marker in ('// dxsdk', '// platformsdk'):
            with self.subTest(marker=marker, form='top'):
                self.assertEqual(self.compiler_findings('src/a.cpp', 'int x;\n', marker + '\nint x;\n'), [])
            with self.subTest(marker=marker, form='after comment'):
                self.assertEqual(self.compiler_findings('src/a.cpp', '// note\nint x;\n',
                                                        '// note\n' + marker + '\nint x;\n'), [])
            for new in ('int x;\n' + marker + '\n', '/*\n' + marker + '\n*/\nint x;\n',
                        '// note \\\n' + marker + '\nint x;\n', '#include "a.h"\n' + marker + '\nint x;\n'):
                with self.subTest(marker=marker, new=new):
                    old = new.replace(marker + '\n', '')
                    findings = self.compiler_findings('src/a.cpp', old, new)
                    self.assertTrue(findings)
                    self.assertTrue(any('line of its own' in f.message for f in findings), findings)

    def test_existing_late_sdk_opt_in_stays_unchanged(self):
        old = 'int x;\n// dxsdk\n'
        self.assertEqual(self.compiler_findings('src/a.cpp', old, 'int y;\n// dxsdk\n'), [])


if __name__ == '__main__':
    unittest.main()
