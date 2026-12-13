"""Focused offline tests for MSVC IA-32 / x86 C decorated function-name indexing."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import msvc_symbol
import navigate
import navigator_index as index
from tools.gates.git_objects import Git


class MsvcSymbolParserTests(unittest.TestCase):
    def test_templates_without_demangled_labels(self):
        cases = [
            # Class template members, nested templates, template ctors/dtors
            ("?push_back@?$vector@HV?$allocator@H@_STL@@@_STL@@QAEXABH@Z", "_STL::vector::push_back"),
            ("?begin@iterator@?$list@PAUFoo@@V?$allocator@PAUFoo@@@_STL@@@_STL@@QAE?AV012@XZ",
             "_STL::list::iterator::begin"),
            ("??0?$Box@H@@QAE@XZ", "Box::Box"),
            ("??1?$Box@H@@UAE@XZ", "Box::~Box"),
            ("??0?$Inner@H@?$Outer@M@NS@@QAE@XZ", "NS::Outer::Inner::Inner"),
            # Function templates, templated constructors, operator templates
            ("??$swap@H@_STL@@YAXAAH0@Z", "_STL::swap"),
            ("??$initSubsystem@VRender@@@@YAXPAVRender@@@Z", "initSubsystem"),
            ("??$?0PAD@?$basic_string@DV?$char_traits@D@_STL@@V?$allocator@D@2@@_STL@@QAE@PAD0@Z",
             "_STL::basic_string::basic_string"),
            ("??$?8$$CBHH@_STL@@YA_NABU?$pair@$$CBHH@0@0@Z", "_STL::operator=="),
            ("??$?6D@@YAAAVDebug@@AAV0@ABV?$StringBase@D@@@Z", "operator<<"),
            ("??$?MVAsciiString@@V0@@_STL@@YA_NABU?$pair@VAsciiString@@V1@@0@0@Z", "_STL::operator<"),
            ("??$?_0H@Math@@YAAAHAAHH@Z", "Math::operator/="),
            # Non-type template parameters: ints (pos/neg/hex), symbol refs, arrays, fn/member ptrs
            ("??0?$CategoryModuleInfo@$0A@@FXParticleSystem@@QAE@XZ",
             "FXParticleSystem::CategoryModuleInfo::CategoryModuleInfo"),
            ("?calc@?$Fixed@$0?0$0EA@@@QBEHXZ", "Fixed::calc"),
            ("??0?$ConcreteModuleClass@V?$ModuleTag@$01$E?KEY@FXParticleSystem@@3PBDB@2@@FXParticleSystem@@QAE@XZ",
             "FXParticleSystem::ConcreteModuleClass::ConcreteModuleClass"),
            ("?run@?$Callback@$1?OnTick@Engine@@SAXH@Z@@QAEXXZ", "Callback::run"),
            ("?bind@?$MemCb@$H?Step@Actor@@QAEXH@ZA@@@QAEXXZ", "MemCb::bind"),
            ("?size@?$ArrBox@$$BY03D@@QBEIXZ", "ArrBox::size"),
            ("?ptr@?$ArrPtr@PAY03H@@QBEPAXXZ", "ArrPtr::ptr"),
            ("?apply@?$Invoker@P6AHHZZ@@QAEXXZ", "Invoker::apply"),
            ("?call@?$MemFn@P8Widget@@AEHH@Z@@QAEXXZ", "MemFn::call"),
            ("?field@?$MemData@PQWidget@@H@@QAEXXZ", "MemData::field"),
            ("?bare@?$Sig@$$A6AXH@Z@@QAEXXZ", "Sig::bare"),
            # Backreferences (strict single-@) and anonymous namespace
            ("?Foo@0@QAEXXZ", "Foo::Foo"),
            ("??0?$Node@H@0@QAE@XZ", "Node::Node::Node"),
            ("?helper@?A0x1234ABCD@@YAXXZ", "`anonymous namespace'::helper"),
            ("?helper@?A0xHASH@@YAXXZ", "`anonymous namespace'::helper"),
            ("?helper@Foo@?A0x1234ABCD@@QAEXXZ", "`anonymous namespace'::Foo::helper"),
            # Variadic-only, const array NTTP, member-data array pointer, vtordispex, vtordisp, adjustor
            ("?log@@YAXZZ", "log"),
            ("?arr@?$MemArr@PQWidget@@Y03H@@QAEXXZ", "MemArr::arr"),
            ("?carr@?$Arr@$$CBY03H@@QAEXXZ", "Arr::carr"),
            ("?Step@Actor@UI@@$R4A@4PPPPPPPM@A@AEXXZ", "UI::Actor::Step"),
            ("?CreateMovieClip@ArmyHeroIcon@UI@@$4PPPPPPPM@A@AEHXZ", "UI::ArmyHeroIcon::CreateMovieClip"),
            ("?CreateModule@?$ConcreteModuleTemplate@UTag@FX@@@FX@@W7AEPAXXZ",
             "FX::ConcreteModuleTemplate::CreateModule"),
        ]
        for sym, expected in cases:
            with self.subTest(sym=sym):
                self.assertEqual(msvc_symbol.mangled_name(sym), expected)
                self.assertEqual(index.symbol_name(sym, ""), expected)
                self.assertEqual(index.symbol_search_names(sym, ""), (expected,))

    def test_global_and_member_operators(self):
        cases = [
            ("??2@YAPAXI@Z", "operator new"),
            ("??3@YAXPAX@Z", "operator delete"),
            ("??_U@YAPAXI@Z", "operator new[]"),
            ("??_V@YAXPAX@Z", "operator delete[]"),
            ("??H@YA?AVVec3@@ABV0@0@Z", "operator+"),
            ("??G@YA?AVVec3@@ABV0@0@Z", "operator-"),
            ("??D@YA?AVVec3@@ABV0@M@Z", "operator*"),
            ("??O@YA_NABVKey@@0@Z", "operator>"),
            ("??_0Coord2D@@QAEAAV0@M@Z", "Coord2D::operator/="),
            ("??4?$SimpleDynVecClass@H@@QAEAAV0@ABV0@@Z", "SimpleDynVecClass::operator="),
            ("??A?$CSimpleArray@G@ATL@@QAEAAGH@Z", "ATL::CSimpleArray::operator[]"),
            ("??R?$Pred@H@@QBE_NH@Z", "Pred::operator()"),
        ]
        for sym, expected in cases:
            with self.subTest(sym=sym):
                self.assertEqual(index.symbol_name(sym, ""), expected)
                self.assertEqual(index.symbol_search_names(sym, ""), (expected,))

    def test_deleting_destructors_keep_decl_name_empty_and_expose_both_search_spellings(self):
        cases = [
            ("??_GCommandList@@UAEPAXI@Z", "",
             ("CommandList::`scalar deleting dtor'", "CommandList::`scalar deleting destructor'")),
            ("??_GMeasure@Demo@@UAEPAXI@Z",
             "public: virtual void * __thiscall Demo::Measure::`scalar deleting destructor'(unsigned int)",
             ("Demo::Measure::`scalar deleting dtor'", "Demo::Measure::`scalar deleting destructor'")),
            ("??_E?$CategoryModuleTemplate@$07@FX@@UAEPAXI@Z",
             "public: virtual void * __thiscall FX::CategoryModuleTemplate<8>::`vector deleting dtor'(unsigned int)",
             ("FX::CategoryModuleTemplate::`vector deleting dtor'",
              "FX::CategoryModuleTemplate::`vector deleting destructor'")),
            ("??_EW3DGameLogic@@WM@AEPAXI@Z", "",
             ("W3DGameLogic::`vector deleting dtor'", "W3DGameLogic::`vector deleting destructor'")),
        ]
        for sym, label, expected_search in cases:
            with self.subTest(sym=sym):
                self.assertEqual(index.symbol_name(sym, label), "")
                self.assertEqual(index.symbol_search_names(sym, label), expected_search)

    def test_stdcall_and_fastcall_decoration_and_plain_c_preservation(self):
        cases = [
            ("_WinMain@16", "", "WinMain", ("WinMain", "_WinMain@16")),
            ("_AIL_serve@0", "_AIL_serve@0", "AIL_serve", ("AIL_serve", "_AIL_serve@0")),
            ("__CxxThrowException@8", "", "_CxxThrowException", ("_CxxThrowException", "__CxxThrowException@8")),
            ("___WSAFDIsSet@8", "", "__WSAFDIsSet", ("__WSAFDIsSet", "___WSAFDIsSet@8")),
            ("@VP6_DecodeBool128@4", "", "VP6_DecodeBool128", ("VP6_DecodeBool128", "@VP6_DecodeBool128@4")),
        ]
        for sym, label, expected_decl, expected_search in cases:
            with self.subTest(sym=sym):
                self.assertEqual(index.symbol_name(sym, label), expected_decl)
                self.assertEqual(index.symbol_search_names(sym, label), expected_search)
        # Plain COFF __cdecl names with leading underscore must NOT lose their underscore.
        self.assertEqual(index.symbol_name("_Add16Bits", ""), "_Add16Bits")
        self.assertEqual(index.symbol_search_names("_Add16Bits", ""), ("_Add16Bits",))

    def test_labelled_and_unlabelled_consistency(self):
        cases = [
            ("?helper@Foo@?A0x1234ABCD@@QAEXXZ",
             "public: void __thiscall `anonymous namespace'::Foo::helper(void)",
             "`anonymous namespace'::Foo::helper"),
            ("?CreateMovieClip@ArmyHeroIcon@UI@@$4PPPPPPPM@A@AEHXZ",
             "[thunk]: public: virtual int __thiscall UI::ArmyHeroIcon::CreateMovieClip`vtordisp{-4, 0}'(void)",
             "UI::ArmyHeroIcon::CreateMovieClip"),
            ("?DoXfer@Node@@WM@AEXAAVXfer@@@Z",
             "[thunk]: public: virtual void __thiscall Node::DoXfer`adjustor{12}'(class Xfer &)",
             "Node::DoXfer"),
            ("??6?$Box@H@@QAE_NH@Z",
             "public: bool __thiscall Box<int>::operator<<(int)",
             "Box::operator<<"),
        ]
        for sym, label, expected in cases:
            with self.subTest(sym=sym):
                self.assertEqual(index.symbol_name(sym, ""), expected)
                self.assertEqual(index.symbol_name(sym, label), expected)
                self.assertEqual(index.symbol_search_names(sym, ""), (expected,))
                self.assertEqual(index.symbol_search_names(sym, label), (expected,))

    def test_scope_and_input_length_bounds(self):
        # Exactly MAX_SCOPES (64) scopes is accepted; 65 is rejected.
        scopes_64 = "".join(f"S{k}@" for k in range(msvc_symbol.MAX_SCOPES))
        scopes_65 = "".join(f"S{k}@" for k in range(msvc_symbol.MAX_SCOPES + 1))
        ok_64 = f"?f@{scopes_64}@QAEXXZ"
        bad_65 = f"?f@{scopes_65}@QAEXXZ"
        expected_64 = "::".join([*(f"S{k}" for k in reversed(range(msvc_symbol.MAX_SCOPES))), "f"])
        self.assertEqual(msvc_symbol.mangled_name(ok_64), expected_64)
        self.assertIsNone(msvc_symbol.parse_symbol(bad_65))

        # Nested type qualified name also enforces MAX_SCOPES.
        ok_nested = f"?f@Box@@QAEXV{scopes_64}@@Z"
        bad_nested = f"?f@Box@@QAEXV{scopes_65}@@Z"
        self.assertEqual(msvc_symbol.mangled_name(ok_nested), "Box::f")
        self.assertIsNone(msvc_symbol.parse_symbol(bad_nested))

        # Exactly MAX_INPUT_LEN (16 KiB) is accepted; MAX_INPUT_LEN + 1 is rejected.
        prefix, suffix = "?", "@@YAXXZ"
        max_ident_len = msvc_symbol.MAX_INPUT_LEN - len(prefix) - len(suffix)
        ok_16k = prefix + ("a" * max_ident_len) + suffix
        bad_16k_plus_1 = prefix + ("a" * (max_ident_len + 1)) + suffix
        self.assertEqual(len(ok_16k), msvc_symbol.MAX_INPUT_LEN)
        self.assertEqual(msvc_symbol.mangled_name(ok_16k), "a" * max_ident_len)
        self.assertIsNone(msvc_symbol.parse_symbol(bad_16k_plus_1))

        # Stdcall also respects MAX_INPUT_LEN.
        std_ok = "_" + ("a" * (msvc_symbol.MAX_INPUT_LEN - 3)) + "@4"
        std_bad = "_" + ("a" * (msvc_symbol.MAX_INPUT_LEN - 2)) + "@4"
        self.assertEqual(len(std_ok), msvc_symbol.MAX_INPUT_LEN)
        self.assertIsNotNone(msvc_symbol.parse_symbol(std_ok))
        self.assertIsNone(msvc_symbol.parse_symbol(std_bad))

    def test_fail_closed_on_unsupported_malformed_data_and_deep_inputs(self):
        deep = "?f@" + "?$A@" * 70 + "H" + "@" * 70 + "@QAEXXZ"
        huge_hex = "?f@?$Box@$0" + ("P" * (msvc_symbol.MAX_HEX_DIGITS + 1)) + "@@@QAEXXZ"
        huge_stdcall = "_Big@" + ("4" * 5000)
        rejected = [
            "",
            "??BAsciiString@@QAE?AVUnicodeString@@XZ",       # conversion operator
            "??__E?Global@@3HA@@YAXXZ",                      # dynamic initializer
            "??__F?Global@@3HA@@YAXXZ",                      # dynamic atexit destructor
            "??_9@$BBE@AE",                                  # vcall thunk
            "??_7Measure@Demo@@6B@",                         # vftable (not a function)
            "??_D?$basic_fstream@D@_STL@@QAEXXZ",            # vbase dtor
            "??0LineSegment@?7??Render@Streak@@QAEXXZ@@QAE@XZ",  # local nested class
            "?g_count@@3HA",                                 # global data symbol
            "?s_inst@Foo@@0PAV1@A",                          # static data member
            "?Foo@Bar@@",                                    # truncated encoding
            "?a@@Y",                                         # truncated global signature
            "?a@@QAE",                                       # truncated member signature
            "?a@@$0",                                        # truncated vtordisp encoding
            "?a@Foo@@QAE",                                   # truncated member return type
            "?a@Foo@@$0",                                    # truncated vtordisp offsets
            "?a@Foo@@$4PPPPPPPM@A@",                         # truncated vtordisp signature
            "?a@Foo@@$RA@4PPPPPPPM@A@AEXXZ",                 # invalid vtordispex access code
            "?a@@YAXXZjunk",                                 # junk-appended global function
            "?a@Foo@@QAEXXZ@",                               # trailing '@' after signature
            "?a@@YAH@Z",                                     # empty fixed param list '@'
            "?a@@YA@XZ",                                     # '@' return type on non-ctor/dtor
            "?a@@YAZXZ",                                     # ellipsis 'Z' used as return type
            "?a@@YAXPAZ@Z",                                  # pointer to ellipsis 'Z'
            "?a@@YAXHX@Z",                                   # bare 'void' in multi-param list
            "?a@@YA0XZ",                                     # type backref as return type
            "?a@@YAXPA0@Z",                                  # type backref as pointee type
            "?a@@QAEXXZ",                                    # member storage with no class scope
            "??0Foo@@YA@XZ",                                 # ctor with global storage
            "??0Foo@@SA@XZ",                                 # ctor with static storage
            "??_GFoo@@YAPAXI@Z",                             # deleting dtor with global storage
            "??_GFoo@@SAPAXI@Z",                             # deleting dtor with static storage
            "??_GFoo@@UAE@I@Z",                              # deleting dtor with '@' return type
            "?f@?$A@$$AAH@@QAEXXZ",                          # invalid $$AA modified type
            "?f@?$A@PA6AXXZ@@QAEXXZ",                        # invalid CV before func-ptr '6'
            "?f@?$A@AQWidget@@H@@QAEXXZ",                    # invalid ref to member data
            "?Foo@0@@QAEXXZ",                                # duplicate '@' after scope backref
            "?Foo@0@@",                                      # truncated backref encoding
            "?Foo@0@@3HA",                                   # data symbol after backref
            "?Foo@Bar@@@QAEXXZ",                             # spurious extra '@'
            "?Foo@5@QAEXXZ",                                 # out-of-range backref
            "??0@QAE@XZ",                                    # ctor with no class scope
            "??1@QAE@XZ",                                    # dtor with no class scope
            "??_G@UAEPAXI@Z",                                # deleting dtor with no class scope
            "??$bad@!@Box@@QAEXXZ",                          # unknown template arg byte
            "??$unclosed@H",                                 # unclosed template arg list
            "?insert@?$set@PAUA|B@@_STL@@QAEXXZ",            # pipe-merged non-identifier type
            "?f@Box@@QAEXPAUA|B@@@Z",                        # pipe-merged parameter type
            "_BadAlign@3",                                   # non-4-byte x86 stdcall stack size
            "_LeadingZero@04",                               # leading zero in stdcall stack size
            "_DoubleZero@00",                                # double zero in stdcall stack size
            huge_stdcall,                                    # excessive stdcall digit count
            "Unwind@00b5b514",                               # unwind label, not stdcall/fastcall
            "__ehhandler$?Foo@Bar@@QAEXXZ",                  # EH handler wrapper
            "$L10007",                                       # compiler internal label
            deep,                                            # recursion depth limit
            huge_hex,                                        # excessive encoded-uint hex width
            "?nonascii_\u00e9@@YAXXZ",                       # non-ASCII symbol
        ]
        for sym in rejected:
            with self.subTest(sym=sym[:60]):
                self.assertIsNone(msvc_symbol.parse_symbol(sym))
                self.assertEqual(index.symbol_name(sym, ""), "")
                self.assertEqual(index.symbol_search_names(sym, ""), ())


class NavigatorNameQueryTests(unittest.TestCase):
    revision = "a" * 40
    tu_a = "src/a/Sample.cpp"
    tu_b = "src/b/Sample.cpp"

    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(index.SCHEMA)
        files = {
            "include/Sample.h": b"struct CommandList { virtual ~CommandList(); };\n",
            self.tu_a: b"// FUNCTION: BFME2 0x100\n// FUNCTION: BFME2 0x120\n",
            self.tu_b: b"// FUNCTION: BFME2 0x200\n// FUNCTION: BFME2 0x220\n",
        }
        entries = {p: SimpleNamespace(oid=p, regular=True) for p in files}
        git = SimpleNamespace(read_blob=lambda oid, limit: (len(files[oid]), files[oid]))
        anchors, coverage = index.index_sources(self.db, git, entries)
        rows = {
            # Sibling template instantiations: 0x100 has demangled label, 0x200 does NOT.
            0x100: dict(role="owned", object="a", size=16,
                        name="?do_out@?$codecvt@D@@QBEHXZ",
                        accepted_names=["??$?8H@_STL@@YA_NHH@Z"]),
            0x200: dict(role="owned", object="b", size=16,
                        name="?do_out@?$codecvt@G@@QBEHXZ",
                        accepted_names=["??$?8G@_STL@@YA_NGG@Z"]),
            # Deleting destructors (with and without demangled label)
            0x120: dict(role="owned", object="a", size=24,
                        name="??_GCommandList@@UAEPAXI@Z", accepted_names=[]),
            0x140: dict(role="comdat", object="a", size=24,
                        name="??_E?$Vec@H@NS@@UAEPAXI@Z", accepted_names=[]),
            # Global operators without demangled labels
            0x160: dict(role="owned", object="a", size=12,
                        name="??2@YAPAXI@Z", accepted_names=[]),
            0x220: dict(role="owned", object="b", size=12,
                        name="??2@YAPAXIPBDH@Z", accepted_names=[]),
            0x240: dict(role="owned", object="b", size=12,
                        name="??_V@YAXPAX@Z", accepted_names=[]),
            # stdcall and fastcall
            0x260: dict(role="thunk", object="b", size=8,
                        name="_WinMain@16", accepted_names=[]),
            0x280: dict(role="owned", object="b", size=16,
                        name="@FastDecode@4", accepted_names=[]),
            # vtordisp thunk whose LLVM label has backtick suffix
            0x2A0: dict(role="thunk", object="b", size=10,
                        name="?Step@Actor@UI@@$4PPPPPPPM@A@AEXXZ", accepted_names=[]),
        }
        labels = {
            "?do_out@?$codecvt@D@@QBEHXZ": "public: int __thiscall codecvt<char>::do_out(void)const ",
            "??_GCommandList@@UAEPAXI@Z": "public: virtual void * __thiscall CommandList::`scalar deleting dtor'(unsigned int)",
            "?Step@Actor@UI@@$4PPPPPPPM@A@AEXXZ": "[thunk]: public: virtual void __thiscall UI::Actor::Step`vtordisp{-4, 0}'(void)",
        }
        index.insert_rows(self.db, rows, {"a": self.tu_a, "b": self.tu_b}, anchors, labels, {})
        meta = dict(schema=index.VERSION, revision=self.revision, checker=None,
                    measured=0, hosted_verified=False, header_inventory=coverage)
        self.view = navigate.Search(self.db, meta, prepared=False)

    def _assert_indexed(self, query, limit=12):
        statements = []
        self.db.set_trace_callback(statements.append)
        try:
            res = self.view.find(query, limit)
        finally:
            self.db.set_trace_callback(None)
        self.assertTrue(statements)
        for sql in statements:
            plan = [r[3] for r in self.db.execute("EXPLAIN QUERY PLAN " + sql)]
            self.assertFalse(any(step.startswith("SCAN ") for step in plan), (query, sql, plan))
            self.assertNotIn(" LIKE ", sql.upper())
        return res

    def test_literal_operator_stars_and_compiler_declarations(self):
        extra = {
            0x300: dict(role="owned", object="a", size=8, name="??DBox@@QAEHH@Z", accepted_names=[]),
            0x310: dict(role="owned", object="a", size=8, name="??JBox@@QAEHH@Z", accepted_names=[]),
            0x320: dict(role="owned", object="a", size=8, name="??XBox@@QAEHH@Z", accepted_names=[]),
            0x330: dict(role="owned", object="a", size=8, name="??0Rva00000330@@QAE@XZ",
                        accepted_names=["??0Real@@QAE@XZ", "__ehhandler$?Read@Real@@QAEXXZ"]),
            0x340: dict(role="owned", object="a", size=8, name="?rva00000340@Box@@QAEXXZ",
                        accepted_names=["?First@Box@@QAEXXZ", "?Second@Box@@QAEXXZ"]),
        }
        index.insert_rows(self.db, extra, {"a": self.tu_a}, {}, {}, {})
        for op, rva in (("operator*", "0x00000300"), ("operator->*", "0x00000310")):
            for query in ("name:" + op, "name:Box::" + op, "context:name:" + op,
                          "where:name:" + op + " tu:" + self.tu_a, "context:Box::" + op):
                with self.subTest(query=query):
                    self.assertEqual(self._assert_indexed(query)["function"]["rva"], rva)
        self.assertTrue(self._assert_indexed("name:Box::oper*")["ambiguous"])
        self.assertEqual(self._assert_indexed("context:0x330")["declaration_name"], "Real::Real")
        self.assertEqual(self._assert_indexed("context:0x340")["declaration_name"], "Box::rva00000340")
        self.assertEqual(self._assert_indexed("context:__ehhandler$?Read@Real@@QAEXXZ")["function"]["rva"],
                         "0x00000330")
        self.assertEqual(self._assert_indexed("context:_WinMain@16")["declaration_name"], "WinMain")
        for query in ("context:CommandList::`scalar deleting dtor'",
                      "context:name:CommandList::`scalar deleting destructor'"):
            self.assertIsNone(self._assert_indexed(query)["declaration_name"])
        self.assertEqual(self._assert_indexed(
            "where:name:CommandList::`scalar deleting dtor' tu:" + self.tu_a)["function"]["rva"], "0x00000120")

    def test_search_only_aliases_survive_ambiguous_summaries(self):
        symbols = ("??_GHelper@@UAEPAXI@Z", "_Helper@16")
        rows = {rva: dict(role="owned", object="a", size=8, name="Local" + str(rva), accepted_names=list(symbols))
                for rva in (0x400, 0x410)}
        index.insert_rows(self.db, rows, {"a": self.tu_a}, {}, {}, {})
        for alias, term in zip(symbols, ("Helper::`scalar deleting destructor'", "_Helper@16")):
            for query in ("name:" + term, "where:name:" + term + " role:owned"):
                res = self._assert_indexed(query, limit=1)
                self.assertTrue(res["ambiguous"] and res["truncated"])
                self.assertEqual(res["matches"][0]["matched_aliases"], [{"name": alias}])

    def test_no_false_unique_collapse_and_ambiguity_survives_limit_one(self):
        both = self._assert_indexed("name:codecvt::do_out")
        self.assertTrue(both["ambiguous"])
        self.assertEqual([m["rva"] for m in both["matches"]], ["0x00000100", "0x00000200"])
        tight = self._assert_indexed("name:codecvt::do_out", limit=1)
        self.assertTrue(tight["ambiguous"] and tight["truncated"])
        self.assertEqual([m["rva"] for m in tight["matches"]], ["0x00000100"])
        # Disambiguate template overload by TU in where:
        one = self._assert_indexed("where:name:codecvt::do_out tu:b/Sample.cpp")
        self.assertFalse(one["ambiguous"])
        self.assertEqual(one["function"]["rva"], "0x00000200")
        # Operator template aliases on both rows stay ambiguous and surface matched_aliases
        ops = self._assert_indexed("name:_STL::operator==")
        self.assertTrue(ops["ambiguous"])
        self.assertEqual([m["rva"] for m in ops["matches"]], ["0x00000100", "0x00000200"])
        self.assertEqual(ops["matches"][0]["matched_aliases"][0]["name"], "??$?8H@_STL@@YA_NHH@Z")
        self.assertEqual(ops["matches"][1]["matched_aliases"][0]["name"], "??$?8G@_STL@@YA_NGG@Z")

    def test_deleting_dtors_global_ops_stdcall_vtordisp_and_fail_closed_queries(self):
        # Deleting destructors findable by both LLVM `dtor' and MSVC `destructor' spellings
        for q in (
            "name:CommandList::`scalar deleting dtor'",
            "name:CommandList::`scalar deleting destructor'",
        ):
            res = self._assert_indexed(q)
            self.assertFalse(res["ambiguous"])
            self.assertEqual(res["function"]["rva"], "0x00000120")
        vec_del = self._assert_indexed("name:NS::Vec::`vector deleting dtor'")
        self.assertEqual(vec_del["function"]["rva"], "0x00000140")
        # Numeric context on deleting dtor does NOT fabricate a header declaration_name
        ctx = self._assert_indexed("context:0x120")
        self.assertIsNone(ctx["declaration_name"])
        self.assertNotIn("header_candidates", ctx)

        # Global free operators preserve ambiguity across overloads
        op_new = self._assert_indexed("name:operator new")
        self.assertTrue(op_new["ambiguous"])
        self.assertEqual([m["rva"] for m in op_new["matches"]], ["0x00000160", "0x00000220"])
        op_del_arr = self._assert_indexed("name:operator delete[]")
        self.assertEqual(op_del_arr["function"]["rva"], "0x00000240")

        # stdcall and fastcall work by both C name and decorated name
        for q, expected in (
            ("name:WinMain", "0x00000260"),
            ("name:_WinMain@16", "0x00000260"),
            ("name:FastDecode", "0x00000280"),
            ("name:@FastDecode@4", "0x00000280"),
            ("name:UI::Actor::Step", "0x000002A0"),
        ):
            with self.subTest(query=q):
                res = self._assert_indexed(q)
                self.assertEqual(res["function"]["rva"], expected)

        # Unsupported name: syntax fails closed (never guesses)
        for bad in ("name:codecvt::do_out(void)", "name:codecvt::do_out const", "name:codecvt<char>::do_out"):
            with self.subTest(query=bad):
                res = self._assert_indexed(bad)
                self.assertEqual(res["matches"], [])
                self.assertFalse(res["ambiguous"])


class OverlayPreservationTests(unittest.TestCase):
    tu = "src/One.cpp"

    def test_overlay_preserves_identity_provenance_and_new_name_lookups(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            db_path = root / "index.db"
            repo.mkdir()
            with Git(repo) as git:
                git.run("init", "-q")

                def commit(files, msg):
                    for rel, data in files.items():
                        target = repo / rel
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(data)
                    git.run("add", "-A")
                    git.run("-c", "user.name=Test", "-c", "user.email=test@example.com",
                            "commit", "-q", "-m", msg)
                    return git.run("rev-parse", "HEAD").decode("ascii").strip()

                ledger = {
                    "snapshot": "0" * 64,
                    "objects": [{"object_id": "a", "tu": self.tu}],
                    "rows": [
                        {"rva": "0x00000100", "size": 16, "role": "owned", "object": "a",
                         "name": "?push@?$Box@H@@QAEXH@Z", "accepted_names": []},
                        {"rva": "0x00000120", "size": 16, "role": "owned", "object": "a",
                         "name": "??_G?$Box@H@@UAEPAXI@Z", "accepted_names": []},
                        {"rva": "0x00000140", "size": 8, "role": "owned", "object": "a",
                         "name": "_WinMain@16", "accepted_names": []},
                    ],
                }
                base = commit({
                    "config/map.json": json.dumps(ledger).encode(),
                    "config/demangled.json": b"{}",
                    "include/Box.h": b"struct Box {};\n",
                    self.tu: (
                        b'#include "Box.h"\n'
                        b"// FUNCTION: BFME2 0x100\nvoid Box::push(int) {}\n"
                        b"// FUNCTION: BFME2 0x120\nvoid Box::del() {}\n"
                        b"// FUNCTION: BFME2 0x140\nint WinMain() { return 0; }\n"
                    ),
                }, "base")
                index.create(repo, db_path, base, references=False, prepare=True)

                head = commit({
                    self.tu: (
                        b'#include "Box.h"\n'
                        b"// shifted comment\n"
                        b"// FUNCTION: BFME2 0x100\nvoid Box::push(int) {}\n"
                        b"// FUNCTION: BFME2 0x120\nvoid Box::del() {}\n"
                        b"// FUNCTION: BFME2 0x140\nint WinMain() { return 0; }\n"
                    ),
                }, "shift")

                with closing(navigate.Navigator(db_path, head, refresh_from=base, repo=repo)) as nav:
                    self.assertTrue(nav.meta["navigation_only"])
                    self.assertEqual(nav.meta["refreshed_from"], base)
                    self.assertEqual(nav.meta["revision"], head)
                    # New name lookups work cleanly through the overlay with updated physical line
                    push = nav.answer({"revision": head, "query": "name:Box::push"})
                    self.assertTrue(push["navigation_only"])
                    self.assertEqual(push["refreshed_from"], base)
                    self.assertEqual(push["function"]["rva"], "0x00000100")
                    self.assertEqual(push["function"]["line"], 3)
                    self.assertIsNone(push["function"]["status"])
                    self.assertIsNone(push["function"]["proven"])
                    self.assertEqual(nav.find("name:Box::`scalar deleting dtor'")["function"]["rva"], "0x00000120")
                    self.assertEqual(nav.find("name:WinMain")["function"]["rva"], "0x00000140")
                    self.assertEqual(nav.find("name:_WinMain@16")["function"]["rva"], "0x00000140")
                    # Fail-closed overlay provenance guards remain intact
                    with self.assertRaisesRegex(ValueError, "navigation-only overlay"):
                        nav.find("status:MATCH")
                    with self.assertRaisesRegex(ValueError, "navigation-only overlay"):
                        nav.find("pending:One.cpp")

                # Pre-v5 caches (schema 3 and 4) are rejected by both direct open and --refresh-from.
                self.assertEqual(index.VERSION, 5)
                for stale in (3, 4):
                    with self.subTest(stale_schema=stale):
                        with closing(sqlite3.connect(db_path)) as raw_db, raw_db:
                            meta = json.loads(raw_db.execute("SELECT record FROM metadata").fetchone()[0])
                            if stale == 3:
                                self.assertEqual(meta["schema"], 5)
                            meta["schema"] = stale
                            raw_db.execute("UPDATE metadata SET record=?", (json.dumps(meta, sort_keys=True),))
                        with self.assertRaisesRegex(ValueError, "schema"):
                            navigate.Navigator(db_path, base, repo=repo)
                        with self.assertRaisesRegex(ValueError, "schema 5"):
                            navigate.Navigator(db_path, head, refresh_from=base, repo=repo)


if __name__ == "__main__":
    unittest.main()
