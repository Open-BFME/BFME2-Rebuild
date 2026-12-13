import copy
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import struct
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
MANAGED_CHECK = REPO_ROOT / "ci" / "managed-check"
NT2_GEN = REPO_ROOT / "ci" / "managed-nt2" / "engine" / "gen"
NT2_REF = REPO_ROOT / "ci" / "managed-nt2" / "engine" / "reference"
TOOLS_JUDGE = REPO_ROOT / "tools" / "judge"

if str(MANAGED_CHECK) not in sys.path:
    sys.path.insert(0, str(MANAGED_CHECK))

import compare


def build_pe32(text_rva, text_bytes, image_base=0x00400000):
    """Build a minimal valid PE32 image with one .text section at text_rva."""
    dos = bytearray(0x80)
    dos[0:2] = b"MZ"
    struct.pack_into("<I", dos, 0x3C, 0x80)

    pe_sig = b"PE\0\0"
    coff_hdr = struct.pack("<HHIIIHH", 0x014C, 1, 0, 0, 0, 0xE0, 0x0102)
    opt_hdr = bytearray(0xE0)
    struct.pack_into("<H", opt_hdr, 0, 0x010B)          # PE32 magic
    struct.pack_into("<I", opt_hdr, 28, image_base)     # ImageBase
    struct.pack_into("<I", opt_hdr, 32, 0x1000)         # SectionAlignment
    struct.pack_into("<I", opt_hdr, 36, 0x200)          # FileAlignment
    struct.pack_into("<I", opt_hdr, 92, 16)             # NumberOfRvaAndSizes

    raw_offset = 0x200
    raw_size = ((len(text_bytes) + 0x1FF) // 0x200) * 0x200
    vsize = max(len(text_bytes), 0x1000)
    sec_hdr = struct.pack(
        "<8sIIIIIIHHI",
        b".text\0\0\0",
        vsize,
        text_rva,
        raw_size,
        raw_offset,
        0,
        0,
        0,
        0,
        0x60000020,
    )
    head = bytes(dos) + pe_sig + coff_hdr + bytes(opt_hdr) + sec_hdr
    assert len(head) <= raw_offset
    return head + b"\0" * (raw_offset - len(head)) + text_bytes + b"\0" * (raw_size - len(text_bytes))


def build_coff_obj(sections_spec, externs=()):
    """Build a valid i386 Win32 COFF .obj file with COMDAT sections and relocations.

    sections_spec: list of dicts:
        - name: COFF section name (default '.text')
        - symbol: defined code symbol name
        - symbols: optional list of (name, value) in place of `symbol`, emitted in this order
        - data: bytes
        - selection: COMDAT selection (0=non-COMDAT, 1=NODUPLICATES, 2=ANY, 5=ASSOCIATIVE)
        - assoc_section: 1-based section index when selection == 5
        - storage: COFF storage class (default 2=EXTERNAL; use 3=STATIC for $L)
        - symbol_type: COFF symbol type (default 0x20=function; use 0 for data such as $T)
        - characteristics: section flags without the COMDAT bit (default 0x60000020=code)
        - relocs: list of (offset, reloc_type, target_symbol_name)
    externs: iterable of undefined external symbol names referenced by relocations.
    """
    string_table = bytearray(4)

    def encode_name(name):
        raw = name.encode("ascii")
        if len(raw) <= 8:
            return raw.ljust(8, b"\0")
        offset = len(string_table)
        string_table.extend(raw + b"\0")
        return struct.pack("<II", 0, offset)

    sym_records = []
    sym_index = {}

    # Emit section + aux + defined symbol for each section
    for idx, spec in enumerate(sections_spec, 1):
        sec_name = spec.get("name", ".text")
        selection = spec.get("selection", 0)
        assoc_sec = spec.get("assoc_section", 0)
        data = spec["data"]
        relocs = spec.get("relocs", ())
        has_aux = selection > 0
        sym_records.append(struct.pack(
            "<8sIhHBB",
            encode_name(sec_name),
            0,
            idx,
            0,
            3,                      # IMAGE_SYM_CLASS_STATIC
            1 if has_aux else 0,
        ))
        if has_aux:
            aux = bytearray(18)
            struct.pack_into("<I", aux, 0, len(data))
            struct.pack_into("<H", aux, 4, len(relocs))
            struct.pack_into("<h", aux, 12, assoc_sec)
            aux[14] = selection
            sym_records.append(bytes(aux))
        for sym_name, value in spec.get("symbols", [(spec.get("symbol"), 0)]):
            sym_index[sym_name] = len(sym_records)
            sym_records.append(struct.pack(
                "<8sIhHBB",
                encode_name(sym_name),
                value,
                idx,
                spec.get("symbol_type", 0x20),  # function type unless the spec says otherwise
                spec.get("storage", 2), # EXTERNAL (2) or STATIC (3)
                0,
            ))

    for ext in externs:
        if ext not in sym_index:
            sym_index[ext] = len(sym_records)
            sym_records.append(struct.pack("<8sIhHBB", encode_name(ext), 0, 0, 0x20, 2, 0))

    n_sections = len(sections_spec)
    header_size = 20 + 40 * n_sections
    cursor = header_size
    section_headers = []
    body_blob = bytearray()

    for spec in sections_spec:
        sec_name = spec.get("name", ".text")
        data = spec["data"]
        relocs = spec.get("relocs", ())
        selection = spec.get("selection", 0)
        chars = spec.get("characteristics", 0x60000020) | (0x00001000 if selection > 0 else 0)
        raw_ptr = cursor
        body_blob.extend(data)
        cursor += len(data)
        rel_ptr = cursor if relocs else 0
        for off, kind, target in relocs:
            body_blob.extend(struct.pack("<IIH", off, sym_index[target], kind))
            cursor += 10
        section_headers.append(struct.pack(
            "<8sIIIIIIHHI",
            sec_name.encode("ascii")[:8].ljust(8, b"\0"),
            0,
            0,
            len(data),
            raw_ptr,
            rel_ptr,
            0,
            len(relocs),
            0,
            chars,
        ))

    sym_table_ptr = cursor
    struct.pack_into("<I", string_table, 0, len(string_table))
    coff_hdr = struct.pack("<HHIIIHH", 0x014C, n_sections, 0, sym_table_ptr, len(sym_records), 0, 0)
    return coff_hdr + b"".join(section_headers) + bytes(body_blob) + b"".join(sym_records) + bytes(string_table)


def load_judge_module(tmp_root, variant):
    """Load either the managed-nt2 or tools/judge judge.py module in an isolated namespace."""
    home = tmp_root / f"home_{variant}"
    vc_root = home / "vc71"
    (vc_root / "Vc7" / "bin").mkdir(parents=True, exist_ok=True)
    (vc_root / "Vc7" / "bin" / "cl.exe").write_bytes(b"")
    (vc_root / "Vc7" / "include").mkdir(parents=True, exist_ok=True)
    (vc_root / "Vc7" / "lib").mkdir(parents=True, exist_ok=True)
    (vc_root / "Common7" / "IDE").mkdir(parents=True, exist_ok=True)
    wine_z = home / "pilot" / "gen" / "wine" / "dosdevices"
    wine_z.mkdir(parents=True, exist_ok=True)
    if os.name != "nt" and not (wine_z / "z:").exists():
        (wine_z / "z:").symlink_to("/")
    runner_tools = home / "bfme2-runner" / "repo" / "tools"
    runner_tools.parent.mkdir(parents=True, exist_ok=True)
    if not runner_tools.exists():
        try:
            runner_tools.symlink_to(NT2_REF)
        except OSError:
            pass

    if variant == "nt2":
        code_root = NT2_GEN
        ref_root = NT2_REF
        judge_path = NT2_GEN / "bin" / "judge.py"
    else:
        code_root = TOOLS_JUDGE
        ref_root = TOOLS_JUDGE / "runner-tools"
        judge_path = TOOLS_JUDGE / "bin" / "judge.py"

    saved_env = dict(os.environ)
    saved_path = list(sys.path)
    saved_tempdir = tempfile.tempdir
    saved_mods = {}
    clear_names = {
        "checker_configuration", "checker_identity", "host_permits", "result_cache",
        "binary_model", "relocation_proof", "emission_policy", "identity_index",
        "compiler_support", "upstream_proof", "asm_policy", "asm_allowlist",
        "import_aliases", "source_constructs", "cpp", "build", "cl_flags", "stlport_overlay",
    }
    for name in clear_names:
        if name in sys.modules:
            saved_mods[name] = sys.modules.pop(name)
    added_fcntl = False
    try:
        try:
            import fcntl  # noqa: F401
        except ImportError:
            stub_fcntl = types.ModuleType("fcntl")
            stub_fcntl.LOCK_EX = 2
            stub_fcntl.LOCK_NB = 4
            stub_fcntl.LOCK_UN = 8
            stub_fcntl.flock = lambda *_args, **_kwargs: None
            sys.modules["fcntl"] = stub_fcntl
            added_fcntl = True
        os.environ["HOME"] = str(home)
        os.environ["USERPROFILE"] = str(home)
        os.environ["VC71_ROOT"] = str(vc_root)
        os.environ["PILOT_REMOTE"] = "0"
        if variant == "tools":
            os.environ["BFME_JUDGE_STATE"] = str(home / "pilot" / "gen")
            os.environ["BFME_JUDGE_WINEPREFIX"] = str(home / "pilot" / "gen" / "wine")
            os.environ["BFME_JUDGE_RUNNER"] = str(home / "bfme2-runner" / "repo")
        sys.path[:0] = [str(code_root), str(ref_root)]
        spec = importlib.util.spec_from_file_location(f"judge_{variant}", str(judge_path))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.record_replay = lambda *_args, **_kwargs: None
        # The temporary HOME holding the reference helpers is restored after import.
        mod.checker_hash = lambda: mod.IMPORTED_CHECKER
        return mod
    finally:
        os.environ.clear()
        os.environ.update(saved_env)
        sys.path[:] = saved_path
        tempfile.tempdir = saved_tempdir
        if added_fcntl:
            sys.modules.pop("fcntl", None)
        for name in clear_names:
            sys.modules.pop(name, None)
        sys.modules.update(saved_mods)


def run_judge_case(judge, tmpdir, *, tu, object_id, rows, pe_bytes, obj_bytes, source_text, objects=None, eh_parents=None, symbols=None, data_items=None):
    """Stage a minimal job directory and run judge.judge_tu against prebuilt COFF + PE bytes."""
    job = tmpdir / f"job_{hashlib.sha256(obj_bytes + source_text.encode() + json.dumps(symbols or {}).encode() + json.dumps(data_items or []).encode()).hexdigest()[:10]}"
    (job / "obj").mkdir(parents=True, exist_ok=True)
    src_path = job / tu
    src_path.parent.mkdir(parents=True, exist_ok=True)
    src_path.write_text(source_text, encoding="utf-8")

    pe_path = job / "game.dat"
    pe_path.write_bytes(pe_bytes)
    pe_sha = hashlib.sha256(pe_bytes).hexdigest()

    map_doc = {
        "snapshot": "test-snapshot-1",
        "objects": objects or [{"object_id": object_id, "tu": tu}],
        "rows": rows,
    }
    sym_doc = {
        "map_snapshot": "test-snapshot-1",
        "retail_sha256": pe_sha,
        "data_items": list(data_items) if data_items is not None else [],
    }
    if symbols is not None:
        sym_doc["symbols"] = symbols
    if eh_parents is not None:
        sym_doc["eh_parents"] = eh_parents
    (job / "config").mkdir(parents=True, exist_ok=True)
    (job / "config" / "map.json").write_text(json.dumps(map_doc), encoding="utf-8")
    (job / "config" / "symbols.json").write_text(json.dumps(sym_doc), encoding="utf-8")

    expected_rows = [r for r in rows if r.get("object") == object_id and r["role"] in judge.EMITTED]
    exp_path = job / "expected" / (tu[4:] + ".json")
    exp_path.parent.mkdir(parents=True, exist_ok=True)
    exp_path.write_text(json.dumps({"snapshot": "test-snapshot-1", "object": object_id, "rows": expected_rows}), encoding="utf-8")

    obj_path = job / "obj" / (tu.replace("/", "_") + ".obj")
    obj_path.write_bytes(obj_bytes)
    obj_path.with_suffix(".obj.includes.json").write_text("[]", encoding="utf-8")
    obj_path.with_suffix(".obj.compile.json").write_text(json.dumps({
        "source_sha256": hashlib.sha256(src_path.read_bytes()).hexdigest(),
        "object_sha256": hashlib.sha256(obj_bytes).hexdigest(),
        "headers": {},
        "compiler_contract": "test",
    }), encoding="utf-8")

    judge.RETAIL = pe_path
    judge.build.EXE = pe_path
    judge.build.exe_image.cache_clear()
    pe_model = judge.PE(pe_path)
    judge.retail_pe = lambda: pe_model
    judge._coff_snapshot.cache_clear()
    judge.MAP = map_doc
    judge.MAP_NAME_INDEX = judge.map_index(map_doc)["names"]
    judge._EXTENT_MAP = None
    judge.compile_tu = lambda _job, _tu: (obj_path, "", source_text)
    led = {int(r["rva"], 16): (r["size"], r["name"], "") for r in rows}
    return judge.judge_tu(job, tu, led), obj_path


def make_row(rva, size, role, name, obj_id, *, accepted=None, fold_group="", parent=None, parent_rvas="", evidence=""):
    return {
        "rva": f"0x{rva:08X}",
        "size": size,
        "section": ".text",
        "role": role,
        "name": name,
        "accepted_names": list(accepted) if accepted is not None else [name],
        "object": obj_id,
        "object_id": obj_id,
        "fold_group": fold_group,
        "parent": f"0x{parent:08X}" if parent is not None else None,
        "parent_rvas": parent_rvas,
        "evidence": evidence,
    }


def make_pe_layout(base_rva, chunks):
    """Pack (rva, bytes) into a single .text buffer starting at base_rva."""
    max_end = max(rva + len(data) for rva, data in chunks)
    buf = bytearray(max_end - base_rva)
    for rva, data in chunks:
        off = rva - base_rva
        buf[off:off + len(data)] = data
    return build_pe32(base_rva, bytes(buf))


class ComdatPairingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory(prefix="bfme-comdat-test-")
        cls.tmp = Path(cls._tmp.name)
        cls.judges = {
            "nt2": load_judge_module(cls.tmp, "nt2"),
            "tools": load_judge_module(cls.tmp, "tools"),
        }

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_similarity_after_exact_and_named_pairing(self):
        oid = "O00001800"
        tu = "src/Test/DelayedSimilarity.cpp"
        chunks = [(0x1800, b"abcd"), (0x1820, b"12345"), (0x1840, b"0123456789"),
                  (0x1860, b"0123456789"), (0x1880, b"rstuvwxyza")]
        names = ["?exact@@YAXXZ", "?named@@YAXXZ", "?oldA@@YAXXZ", "?oldB@@YAXXZ", "?low@@YAXXZ"]
        rows = [make_row(rva, len(data), "owned", name, oid)
                for (rva, data), name in zip(chunks, names)]
        source = "".join(f"// FUNCTION: BFME2 {r['rva']} size={r['size']} name={r['name']}\n" for r in rows)
        obj = build_coff_obj([
            {"symbol": names[0], "data": b"abcd\xcc\xcc", "selection": 1},
            {"symbol": names[1], "data": b"1----", "selection": 1},
            {"symbol": "?right@@YAXXZ", "data": b"012+++++++", "selection": 1},
            {"symbol": "?left@@YAXXZ", "data": b"012-------", "selection": 1},
            {"symbol": "?other@@YAXXZ", "data": b"rs########", "selection": 1},
        ])
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                result, _ = run_judge_case(judge, self.tmp, tu=tu, object_id=oid, rows=rows,
                                           pe_bytes=make_pe_layout(0x1800, chunks), obj_bytes=obj, source_text=source)
                # Named partials keep sub-threshold scores. Unnamed ties at 30%
                # use descending (ratio, RVA, symbol), regardless of COFF order.
                self.assertEqual([(r["status"], r.get("symbol"), r.get("pct")) for r in result["rows"]],
                                 [("MATCH", names[0], None), ("PARTIAL", names[1], 20.0),
                                  ("PARTIAL", "?left@@YAXXZ", 30.0), ("PARTIAL", "?right@@YAXXZ", 30.0),
                                  ("MISSING", None, None)])

    def test_partial_initializer_scored_at_its_xcu_slot(self):
        oid = "O00001900"
        tu = "src/Test/SlotScore.cpp"
        rows = [make_row(0x1900, 5, "initializer", "_$E1", oid, evidence="X:.CRT$XC slot 0x00001940")]
        obj = build_coff_obj([
            {"symbol": "_$E7", "data": b"ab---\xcc", "storage": 3, "selection": 1},
            {"name": ".CRT$XCU", "symbol": "$S1", "data": bytes(4), "selection": 0, "storage": 3,
             "symbol_type": 0, "characteristics": 0x40300040, "relocs": [(0, 6, "_$E7")]},
        ])
        pe = make_pe_layout(0x1900, [(0x1900, b"abcde"), (0x1940, struct.pack("<I", 0x401900))])
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                result, _ = run_judge_case(judge, self.tmp, tu=tu, object_id=oid, rows=rows,
                                           pe_bytes=pe, obj_bytes=obj, source_text="",
                                           objects=[{"object_id": oid, "tu": tu, "xcu_slots": "0x1940"}])
                row, = result["expected"]
                self.assertEqual((row["status"], row["symbol"], row["pct"]), ("PARTIAL", "_$E7", 40.0))

    def test_local_exact_matches_need_no_similarity_scores(self):
        judge = self.judges["tools"]
        chunks = [(0x1a00 + 16 * i, bytes([i, 0xc3])) for i in range(16)]
        rows = [make_row(rva, len(data), "owned", f"?f{rva}@@YAXXZ", "O00001A00") for rva, data in chunks]
        obj = build_coff_obj([{"symbol": r["name"], "data": data, "selection": 1}
                              for r, (_, data) in zip(rows, chunks)])
        source = "".join(f"// FUNCTION: BFME2 {r['rva']} size={r['size']} name={r['name']}\n" for r in rows)
        with patch.object(judge, "difflib", types.SimpleNamespace(SequenceMatcher=Mock(side_effect=AssertionError))):
            result, _ = run_judge_case(judge, self.tmp, tu="src/Test/ExactScores.cpp", object_id="O00001A00",
                                       rows=rows, pe_bytes=make_pe_layout(0x1a00, chunks),
                                       obj_bytes=obj, source_text=source)
        self.assertEqual([r["status"] for r in result["rows"]], ["MATCH"] * len(chunks))

    def test_named_similarity_size_cutoff_in_both_directions(self):
        oid = "O00001A00"
        # A four-byte body may be scored against at most 4 * 4 + 64 bytes.
        chunks = [(0x1a00, b"abcd"), (0x1b00, b"abcd"),
                  (0x1c00, b"wxyz" + b"-" * 76), (0x1d00, b"wxyz" + b"-" * 77)]
        rows = [make_row(rva, len(data), "owned", f"?f{rva}@@YAXXZ", oid) for rva, data in chunks]
        obj = build_coff_obj([{"symbol": row["name"], "selection": 1, "data": data}
                              for row, data in zip(rows, [b"abcd" + b"-" * 76, b"abcd" + b"-" * 77, b"wxyz", b"wxyz"])])
        source = "".join(f"// FUNCTION: BFME2 {r['rva']} size={r['size']} name={r['name']}\n" for r in rows)
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                result, _ = run_judge_case(judge, self.tmp, tu="src/Test/Limits.cpp", object_id=oid, rows=rows,
                                           pe_bytes=make_pe_layout(0x1a00, chunks), obj_bytes=obj, source_text=source)
                self.assertEqual([(r["status"], r.get("pct")) for r in result["rows"]],
                                 [("PARTIAL", 9.5), ("PARTIAL", 0.0), ("PARTIAL", 9.5), ("PARTIAL", 0.0)])

    def test_named_exact_funclet_with_wrong_parent_gets_no_similarity(self):
        oid = "O00001A00"
        chunks = [(0x1a00, b"abcd"), (0x1a40, b"efgh"), (0x1a80, b"\x83\xc0\x01\xc3")]
        rows = [make_row(0x1a00, 4, "owned", "?A@@YAXXZ", oid),
                make_row(0x1a40, 4, "owned", "?B@@YAXXZ", oid),
                make_row(0x1a80, 4, "unwind", "$L725", oid, parent=0x1a00)]
        source = "".join(f"// FUNCTION: BFME2 {r['rva']} size={r['size']} name={r['name']}\n" for r in rows[:2])
        obj = build_coff_obj([
            {"symbol": rows[0]["name"], "selection": 1, "data": chunks[0][1]},
            {"symbol": rows[1]["name"], "selection": 1, "data": chunks[1][1]},
            {"name": ".text$x", "symbol": "$L725", "selection": 5,
             "assoc_section": 2, "storage": 3, "data": chunks[2][1]},
        ])
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                result, _ = run_judge_case(judge, self.tmp, tu="src/Test/Parent.cpp", object_id=oid, rows=rows,
                                           pe_bytes=make_pe_layout(0x1a00, chunks), obj_bytes=obj, source_text=source)
                self.assertEqual([r["status"] for r in result["rows"]], ["MATCH", "MATCH"])
                self.assertEqual([(r["status"], r.get("symbol"), r.get("pct")) for r in result["expected"]],
                                 [("PARTIAL", "$L725", 0.0)])

    def test_state_records_emitted_provider_only_on_match(self):
        from state_evidence import native_record, validate_native
        outcome = {"object_verified": True, "gates": [], "rows": [],
                   "expected": [{"rva": "0x1000", "status": "MATCH"}],
                   "select_any_providers": [{"rva": 0x1000}]}
        saved = native_record(outcome)
        self.assertEqual(saved["rows"], [])
        self.assertEqual(saved["select_any_matches"], [0x1000])
        validate_native(saved, {"status": "compiled"})
        outcome["expected"][0]["status"] = "PARTIAL"
        self.assertNotIn("select_any_matches", native_record(outcome))

    def test_exact_state_provider_in_single_unit_pr(self):
        from provider_state import for_plan
        from state_evidence import header, native_record
        owner, loser = "src/a.cpp", "src/b.cpp"
        rows = [make_row(0x1000, 1, "owned", "_shared", "first"),
                make_row(0x1010, 1, "owned", "_other", "second")]
        pe = make_pe_layout(0x1000, [(0x1000, b"\xc3"), (0x1010, b"\xc3")])
        objects = [dict(tu=owner, object_id="first", link_index="1"),
                   dict(tu=loser, object_id="second", link_index="2")]
        base, tree = "a" * 40, "b" * 40
        git = Mock()
        git.value.return_value = tree
        for variant, judge in self.judges.items():
            def measure(tu, specs):
                i = int(tu == loser)
                return run_judge_case(judge, self.tmp, tu=tu, object_id=objects[i]["object_id"],
                                      rows=rows, pe_bytes=pe, obj_bytes=build_coff_obj(specs),
                                      objects=objects, source_text=f"// FUNCTION: BFME2 {rows[i]['rva']}\n")[0]
            keeper = measure(owner, [dict(symbol="_shared", data=b"\xc3", selection=2)])
            extra = measure(loser, [dict(symbol="_other", data=b"\xc3", selection=1),
                                    dict(symbol="_shared", data=b"\x90\xc3", selection=2)])
            native = native_record(keeper)
            identity = header(base, tree)
            artifact = self.tmp / "base-state.json"
            entry = {"native": native, "compiler": {"tu": owner, "status": "compiled",
                                                     "dependencies": [["include/a.h", "digest"]]}}
            def verdict(affected=(loser,), changed=(loser,), batch=None, **binding):
                artifact.write_text(json.dumps(identity | binding | {"evidence": {owner: entry}}))
                with patch.dict(os.environ, BFME_PROVIDER_STATE=str(artifact)):
                    plan = for_plan(git, base, affected, changed)
                    git.value.assert_called_with("rev-parse", base + "^{tree}")
                result = copy.deepcopy(extra)
                measured = {loser: result, **(batch or {})}
                with patch.object(compare, "_measure_pair", return_value=({}, measured)):
                    compare.measure_pair(None, judge, plan, None, None, None)
                self.assertEqual(result["rows"], extra["rows"])
                return result

            with self.subTest(variant=variant):
                accepted = verdict()
                self.assertTrue(accepted["object_verified"])
                self.assertIs(accepted["accepted_extras"][-1]["credited"], False)
                self.assertFalse(verdict(sha="0" * 40)["object_verified"])
                self.assertFalse(verdict(affected=(owner, loser))["object_verified"])
                self.assertFalse(verdict(batch={owner: {"object_verified": False}})["object_verified"])
                self.assertFalse(verdict(changed=("include/a.h",))["object_verified"])
                self.assertFalse(verdict(changed=("Include/A.H",))["object_verified"])
                # Even when base_cache serves 100% judged hits so judge.MAP is None,
                # resolve_extras loads config/map.json from the pinned historical_base.
                saved_map = judge.MAP
                try:
                    judge.MAP = None
                    map_git = Mock()
                    map_git.run.return_value = types.SimpleNamespace(
                        stdout=json.dumps(saved_map).encode("utf-8")
                    )
                    artifact.write_text(json.dumps(identity | {"evidence": {owner: entry}}))
                    with patch.dict(os.environ, BFME_PROVIDER_STATE=str(artifact)):
                        plan = for_plan(git, base, (loser,), (loser,))
                    cached_res = copy.deepcopy(extra)
                    compare.resolve_extras(judge, plan | {"historical_base": base}, {loser: cached_res}, git=map_git)
                    self.assertTrue(cached_res["object_verified"])
                    map_git.run.assert_called_once_with("cat-file", "blob", f"{base}:config/map.json")
                finally:
                    judge.MAP = saved_map
                native["object_verified"] = False
                self.assertFalse(verdict()["object_verified"])
                native["object_verified"] = True
                native["rows"][0]["status"] = "PARTIAL"
                self.assertFalse(verdict()["object_verified"])
                native["rows"][0]["status"] = "MATCH"
                del native["select_any_matches"]
                self.assertFalse(verdict()["object_verified"])

    def test_verified_select_any_provider(self):
        owner, loser = "first", "second"
        a, b = "src/a.cpp", "src/b.cpp"
        key = "_shared"
        rows = [make_row(0x1000, 1, "owned", key, owner),
                make_row(0x1010, 1, "owned", "_other", loser)]
        pe = make_pe_layout(0x1000, [(0x1000, b"\xc3"), (0x1010, b"\xc3")])
        for variant, judge in self.judges.items():
            def run(objects, i, specs):
                path, oid, addr = [(a, owner, 0x1000), (b, loser, 0x1010)][i]
                return run_judge_case(judge, self.tmp, tu=path, object_id=oid, rows=rows,
                                      pe_bytes=pe, obj_bytes=build_coff_obj(specs), objects=objects,
                                      source_text=f"// FUNCTION: BFME2 0x{addr:08X}\n")[0]

            for selection, storage, order, data, present, expected in (
                    (2, 2, "1", b"\xc3", True, True),
                    (2, 2, "2", b"\xc3", True, False),
                    (2, 2, "3", b"\xc3", True, False),
                    (2, 2, "", b"\xc3", True, False),
                    (2, 2, "1", b"\xcc", True, False),
                    (2, 2, "1", b"\xc3", False, False),
                    (2, 3, "1", b"\xc3", True, False),
                    *((sel, 2, "1", b"\xc3", True, False) for sel in (1, 3, 4, 6))):
                with self.subTest(variant=variant, selection=selection, storage=storage,
                                  order=order, data=data, present=present):
                    objects = [dict(tu=a, object_id=owner, link_index=order),
                               dict(tu=b, object_id=loser, link_index="2")]
                    provider = run(objects, 0, [dict(symbol=key, data=data, selection=2)])
                    emitted = run(objects, 1, [dict(symbol="_other", data=b"\xc3", selection=1),
                                               dict(symbol=key, data=b"\x90\xc3", selection=selection,
                                                    storage=storage)])
                    self.assertEqual(emitted["unexpected_symbols"], [key])
                    results = {b: emitted}
                    if present:
                        results[a] = provider
                    rows_before = copy.deepcopy(emitted["rows"])
                    judge.resolve_batch_extras(results)
                    self.assertEqual(emitted["rows"], rows_before)
                    self.assertEqual(emitted["unexpected_symbols"], [] if expected else [key])
                    self.assertEqual(emitted["function_match"], 1)
                    self.assertEqual(emitted["object_verified"], expected)
                    if expected:
                        self.assertEqual(emitted["accepted_extras"][0]["provider_tu"], a)
                        self.assertFalse(emitted["accepted_extras"][0]["credited"])

    def test_wrong_provider_relocation_cannot_certify_extra(self):
        a, b = "src/keeper.cpp", "src/extra.cpp"
        objects = [dict(tu=a, object_id="keeper", link_index="1"),
                   dict(tu=b, object_id="extra", link_index="2")]
        rows = [make_row(0x1000, 6, "owned", "_shared", "keeper"),
                make_row(0x1010, 1, "owned", "_other", "extra"),
                make_row(0x1020, 1, "owned", "_right", "unknown"),
                make_row(0x1030, 1, "owned", "_wrong", "unknown")]
        call = b"\xe8" + struct.pack("<i", 0x1020 - 0x1005) + b"\xc3"
        pe = make_pe_layout(0x1000, [(0x1000, call), (0x1010, b"\xc3"),
                                     (0x1020, b"\xc3"), (0x1030, b"\xc3")])
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                a_obj = build_coff_obj([dict(symbol="_shared", data=b"\xe8\0\0\0\0\xc3", selection=2,
                                             relocs=[(1, 20, "_wrong")])], externs=["_wrong"])
                b_obj = build_coff_obj([dict(symbol="_other", data=b"\xc3", selection=1),
                                        dict(symbol="_shared", data=b"\x90\xc3", selection=2)])
                results = {}
                for tu, oid, code, addr in [(a, "keeper", a_obj, 0x1000), (b, "extra", b_obj, 0x1010)]:
                    results[tu], _ = run_judge_case(judge, self.tmp, tu=tu, object_id=oid, rows=rows,
                                                    pe_bytes=pe, obj_bytes=code, objects=objects,
                                                    source_text=f"// FUNCTION: BFME2 0x{addr:08X}\n")
                self.assertEqual(results[a]["rows"][0]["status"], "WRONG_REFERENCE")
                judge.resolve_batch_extras(results)
                self.assertEqual(results[b]["unexpected_symbols"], ["_shared"])

    @unittest.skipUnless(os.environ.get("VC71_CL") and os.environ.get("VC71_LINK"),
                         "set VC71_CL and VC71_LINK to the VC 7.1 executable paths")
    def test_vc71_link_select_any_order(self):
        cl, link = os.environ["VC71_CL"], os.environ["VC71_LINK"]
        judge = self.judges["nt2"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def tool(exe, *args):
                return subprocess.run([exe, *args], cwd=root, capture_output=True,
                                      text=True, check=True).stdout
            for tag, constant in (("a", 7), ("b", 13)):
                (root / (tag + ".cpp")).write_text(
                    'extern "C" {\n'
                    f'int data_{tag} = {constant};\n'
                    f'inline int shared() {{ return data_{tag} + {constant}; }}\n'
                    f'int call_{tag}() {{ return shared(); }}\n}}\n')
                tool(cl, "/nologo", "/c", "/O1", "/Ob0", "/Gy", "/Zl", tag + ".cpp")
            for first, second in (("a", "b"), ("b", "a")):
                banner = tool(link, "/dll", "/noentry", "/nodefaultlib", "/incremental:no",
                     "/opt:noref", "/opt:noicf", "/map:out.map", "/out:out.dll",
                     first + ".obj", second + ".obj")
                self.assertRegex(banner, r"Version 7\.10\.")
                symbols = {n: (int(va, 16), obj) for n, va, obj in re.findall(
                    r"^\s*\w+:\w+\s+(\S+)\s+([0-9a-fA-F]+)\s+(?:f\s+)?(?:i\s+)?(\w+\.obj)\s*$",
                    (root / "out.map").read_text(), re.M)}
                address, kept = symbols["_shared"]
                self.assertEqual(kept, first + ".obj")
                pe = judge.PE(root / "out.dll")
                obj = judge.coff(root / kept)
                sec = obj.symbols[obj.index("_shared")]["section"]
                self.assertEqual(obj.comdat[sec], 2)
                body, relocs = obj.body("_shared")
                self.assertEqual(len(relocs), 1)
                off, kind, target = relocs[0]
                self.assertEqual((kind, target), (6, "_data_" + first))
                expected = bytearray(body)
                struct.pack_into("<I", expected, off, symbols[target][0] + struct.unpack_from("<I", body, off)[0])
                self.assertEqual(pe.read(address - pe.base, len(body)), expected)
                for tag in (first, second):
                    code, refs = judge.coff(root / (tag + ".obj")).body("_call_" + tag)
                    [(off, kind, target)] = refs
                    self.assertEqual((kind, target), (20, "_shared"))
                    caller = symbols["_call_" + tag][0]
                    displacement, = struct.unpack("<i", pe.read(caller - pe.base + off, 4))
                    self.assertEqual(caller + off + 4 + displacement, address)

    def _issue_42_fixture(self):
        tu = "src/Code/GameEngineDevice/Source/W3DDevice/GameLogic/W3DGhostObject.cpp"
        oid = "O00063415"
        base_rva = 0x00001000
        # Retail-accurate bodies (offsets shifted into a compact test PE section)
        rva_rva_ph_owned = 0x00001000      # mirrors 0x000635AB (owned, placeholder, 77 B)
        rva_geom_assign = 0x00001060       # mirrors 0x00063627 (icf_fold, 75 B)
        rva_peek_vmat = 0x000010C0         # mirrors 0x000636C9 (owned, 22 B)
        rva_comdat_ph = 0x000010E0         # mirrors 0x00063BE4 (comdat, placeholder, 79 B)
        rva_unwind = 0x00001140            # mirrors 0x0075E525 (unwind, 14 B)
        rva_ehhandler = 0x00001160         # mirrors 0x0075E575 (ehhandler, 10 B)
        rva_tex_dtor_fold = 0x00001200     # mirrors 0x0017098D (icf_fold, unknown, 12 B)
        rva_release_ref = 0x00001300       # mirrors 0x0061ED10 (icf_fold, unknown, 36 B)

        # Exact retail bytes of MaterialInfoClass::Peek_Vertex_Material (22 B)
        peek_bytes = bytes.fromhex("8b4424043b41187d088b490c8b0481eb0233c0c20400")
        # Exact retail bytes of ~TextureAsset fold: mov ecx,[ecx]; test ecx,ecx; jz +5; jmp rel32; ret
        rel32_to_release = (rva_release_ref - (rva_tex_dtor_fold + 7 + 4)) & 0xFFFFFFFF
        tex_dtor_retail = bytes.fromhex("8b0985c97405e9") + struct.pack("<I", rel32_to_release) + b"\xc3"
        tex_dtor_compiled = bytes.fromhex("8b0985c97405e900000000c3")
        release_bytes = b"\x90" * 35 + b"\xc3"

        # Deliberately high-similarity retail bodies for the unwritten rows so the old bug triggers strongly!
        vdtor_bytes = bytes([0x53, 0x56, 0x8B, 0xF1] + [(i * 7) & 0xFF for i in range(66)] + [0x5E, 0x5B, 0xC2, 0x04, 0x00])
        geom_retail = vdtor_bytes[:-5] + b"\x90\x90\x5E\x5B\xC3"
        ph_owned_retail = vdtor_bytes + b"\x90\x90"
        ph_comdat_retail = vdtor_bytes + b"\x90\x90\x90\x90"
        unwind_retail = bytes.fromhex("8b0985c97405e911223344c39090")
        eh_retail = bytes.fromhex("8b0985c974e911223344")

        pe = make_pe_layout(base_rva, [
            (rva_rva_ph_owned, ph_owned_retail),
            (rva_geom_assign, geom_retail),
            (rva_peek_vmat, peek_bytes),
            (rva_comdat_ph, ph_comdat_retail),
            (rva_unwind, unwind_retail),
            (rva_ehhandler, eh_retail),
            (rva_tex_dtor_fold, tex_dtor_retail),
            (rva_release_ref, release_bytes),
        ])
        rows = [
            make_row(rva_rva_ph_owned, len(ph_owned_retail), "owned",
                     "?rva000635AB@W3DGhostObjectManager@@QAEXHH@Z", oid,
                     accepted=["?rva000635AB@W3DGhostObjectManager@@QAEXHH@Z", "?rva000635AB@Rva000635AB@@QAEXHH@Z"]),
            make_row(rva_geom_assign, len(geom_retail), "icf_fold",
                     "??4GeometryShape@@QAEAAU0@ABU0@@Z", oid, fold_group="F00063627"),
            make_row(rva_peek_vmat, len(peek_bytes), "owned",
                     "?Peek_Vertex_Material@MaterialInfoClass@@QBEPAVVertexMaterialClass@@H@Z", oid),
            make_row(rva_comdat_ph, len(ph_comdat_retail), "comdat",
                     "??0BfmeStringRecord00063BE4@@QAE@ABU0@@Z", oid),
            make_row(rva_unwind, len(unwind_retail), "unwind", "uw_0075e525", oid),
            make_row(rva_ehhandler, len(eh_retail), "ehhandler",
                     "__ehhandler$?snapShot@W3DGhostObject@@UAEXH@Z", oid),
            make_row(rva_tex_dtor_fold, len(tex_dtor_retail), "icf_fold",
                     "??1?$RefCountPtr@VTextureClass@@@@QAE@XZ", "unknown",
                     accepted=[
                         "??1?$RefCountPtr@VTextureClass@@@@QAE@XZ",
                         "??1TextureClass@@QAE@XZ",
                         "??1TextureAsset@@QAE@XZ",
                     ], fold_group="F0017098D"),
            make_row(rva_release_ref, len(release_bytes), "icf_fold",
                     "?Release_Ref@TextureBaseClass@@QAEXXZ", "unknown",
                     accepted=["?Release_Ref@TextureBaseClass@@QAEXXZ", "?ReleaseRef@AssetFactoryBase@@QAEXXZ"],
                     fold_group="F0061ED10"),
        ]
        source = (
            f"// FUNCTION: BFME2 0x{rva_rva_ph_owned:08X} size={len(ph_owned_retail)}\n"
            f"// FUNCTION: BFME2 0x{rva_peek_vmat:08X} size={len(peek_bytes)}\n"
        )
        return {
            "tu": tu, "oid": oid, "pe": pe, "rows": rows, "source": source,
            "rva_peek_vmat": rva_peek_vmat, "rva_tex_dtor_fold": rva_tex_dtor_fold,
            "rva_rva_ph_owned": rva_rva_ph_owned, "rva_geom_assign": rva_geom_assign,
            "rva_unwind": rva_unwind, "rva_ehhandler": rva_ehhandler, "rva_comdat_ph": rva_comdat_ph,
            "peek_bytes": peek_bytes, "tex_dtor_compiled": tex_dtor_compiled,
            "vdtor_bytes": vdtor_bytes, "unwind_retail": unwind_retail, "eh_retail": eh_retail,
        }

    def test_issue_42_header_inline_comdats_not_falsely_paired(self):
        fx = self._issue_42_fixture()
        base_obj = build_coff_obj([])
        # Head: Peek_Vertex_Material (selection=1) + 3 unreferenced select-any COMDATs + associative EH on unreferenced COMDAT
        head_obj = build_coff_obj([
            {"symbol": "?Peek_Vertex_Material@MaterialInfoClass@@QBEPAVVertexMaterialClass@@H@Z",
             "data": fx["peek_bytes"], "selection": 1},
            {"symbol": "??1TextureAsset@@QAE@XZ", "data": fx["tex_dtor_compiled"], "selection": 2,
             "relocs": [(7, 20, "?ReleaseRef@AssetFactoryBase@@QAEXXZ")]},
            {"symbol": "??_ETextureAsset@@QAEPAXI@Z", "data": fx["vdtor_bytes"], "selection": 2},
            {"symbol": "??1TextureBaseClass@@QAE@XZ", "data": fx["tex_dtor_compiled"], "selection": 2,
             "relocs": [(7, 20, "?ReleaseRef@AssetFactoryBase@@QAEXXZ")]},
            # Associative unwind + ehhandler attached to unreferenced ??_ETextureAsset (section 3)
            {"name": ".text$x", "symbol": "$L9901", "data": fx["unwind_retail"], "selection": 5,
             "assoc_section": 3, "storage": 3},
            {"name": ".text$x", "symbol": "__ehhandler$??_ETextureAsset@@QAEPAXI@Z", "data": fx["eh_retail"],
             "selection": 5, "assoc_section": 3},
        ], externs=["?ReleaseRef@AssetFactoryBase@@QAEXXZ"])

        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                base_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=base_obj, source_text=fx["source"])
                head_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=head_obj, source_text=fx["source"])

                owned_by_rva = {int(r["rva"], 16): r for r in head_res["rows"]}
                exp_by_rva = {int(r["rva"], 16): r for r in head_res["expected"]}

                self.assertEqual(owned_by_rva[fx["rva_peek_vmat"]]["status"], "MATCH")
                self.assertEqual(owned_by_rva[fx["rva_peek_vmat"]]["proof"], "proven")
                self.assertEqual(owned_by_rva[fx["rva_rva_ph_owned"]]["status"], "MISSING")
                for exp_rva in (fx["rva_geom_assign"], fx["rva_comdat_ph"], fx["rva_unwind"], fx["rva_ehhandler"]):
                    self.assertEqual(exp_by_rva[exp_rva]["status"], "MISSING",
                                     f"Expected row {hex(exp_rva)} falsely paired: {exp_by_rva[exp_rva]}")

                self.assertEqual(head_res["rejected_extras"], [])
                accepted_map = {e["symbol"]: e["classification"] for e in head_res["accepted_extras"]}
                self.assertEqual(accepted_map["??1TextureAsset@@QAE@XZ"], "extra_duplicate")
                self.assertEqual(accepted_map["??_ETextureAsset@@QAEPAXI@Z"], "extra_unreferenced")
                self.assertEqual(accepted_map["??1TextureBaseClass@@QAE@XZ"], "extra_unreferenced")
                self.assertEqual(accepted_map["$L9901"], "extra_unreferenced")
                self.assertEqual(accepted_map["__ehhandler$??_ETextureAsset@@QAEPAXI@Z"], "extra_unreferenced")
                self.assertNotIn("compiled owned function order differs from retail RVA order",
                                 head_res["verification_blockers"])

                counts, rules, hints = compare.reduction(
                    compare.index({fx["tu"]: base_res}),
                    compare.index({fx["tu"]: head_res}),
                )
                self.assertEqual(counts["gained"], 1)
                self.assertEqual(rules, set(), f"Unexpected refusing rules: {rules}, hints={hints}")

    def _issue_52_fixture(self):
        tu = "src/Code/GameEngine/Source/Common/MapObject.cpp"
        oid = "O0030D3D4"
        base_rva = 0x00002000
        rva_ph_before = 0x00002000     # mirrors 0x0030D6B1 (owned, placeholder, 22 B)
        rva_get_tt = 0x00002040        # mirrors 0x0030D833 (owned, 22 B)
        rva_ph_after = 0x00002080      # mirrors 0x0030DC73 (owned, placeholder, 18 B)
        rva_final_ovr = 0x00002100     # mirrors 0x001E35DF (owned in O001E3647, 14 B)

        # Exact retail bytes of Overridable::friend_getFinalOverride (14 B)
        final_ovr_bytes = bytes.fromhex("8bc1eb028bc28b500485d275f7c3")
        # Exact retail bytes of MapObject::getThingTemplate (22 B) tail-calling rva_final_ovr
        rel32_to_ovr = (rva_final_ovr - (rva_get_tt + 15 + 4)) & 0xFFFFFFFF
        get_tt_retail = bytes.fromhex("8b411885c0740c8b480485c97407e9") + struct.pack("<I", rel32_to_ovr) + bytes.fromhex("33c0c3")
        get_tt_compiled = bytes.fromhex("8b411885c0740c8b480485c97407e90000000033c0c3")

        # High-similarity unwritten placeholder rows
        helper34_bytes = bytes.fromhex("568b742408578d7908a5a5a5") + bytes(range(1, 18)) + bytes.fromhex("5f5ec20400")
        ph_before_retail = bytes.fromhex("568b742408578d7908a5a5a5e899ffffff5f5ec20400")
        ph_after_retail = bytes.fromhex("8bc1eb028bc28b500485d275f790909090c3")

        pe = make_pe_layout(base_rva, [
            (rva_ph_before, ph_before_retail),
            (rva_get_tt, get_tt_retail),
            (rva_ph_after, ph_after_retail),
            (rva_final_ovr, final_ovr_bytes),
        ])
        rows = [
            make_row(rva_ph_before, len(ph_before_retail), "owned",
                     "?bfmeGoBTA@BfmeThingBTA@@QAEXPBUBfmeVecBTA@@@Z", oid),
            make_row(rva_get_tt, len(get_tt_retail), "owned",
                     "?getThingTemplate@MapObject@@QBEPBVThingTemplate@@XZ", oid),
            make_row(rva_ph_after, len(ph_after_retail), "owned",
                     "?rva0030DC73@Rva0030DC73@@QBEABVAsciiString@@XZ", oid),
            make_row(rva_final_ovr, len(final_ovr_bytes), "owned",
                     "?friend_getFinalOverride@Overridable@@QAEPAV1@XZ", "O001E3647",
                     accepted=["?friend_getFinalOverride@Overridable@@QAEPAV1@XZ",
                               "?getFinalOverride@Overridable@@QBEPBV1@XZ"]),
        ]
        source = (
            f"// FUNCTION: BFME2 0x{rva_ph_before:08X} size={len(ph_before_retail)}\n"
            f"// FUNCTION: BFME2 0x{rva_get_tt:08X} size={len(get_tt_retail)}\n"
            f"// FUNCTION: BFME2 0x{rva_ph_after:08X} size={len(ph_after_retail)}\n"
        )
        return {
            "tu": tu, "oid": oid, "pe": pe, "rows": rows, "source": source,
            "rva_ph_before": rva_ph_before, "rva_get_tt": rva_get_tt,
            "rva_ph_after": rva_ph_after, "rva_final_ovr": rva_final_ovr,
            "get_tt_compiled": get_tt_compiled, "final_ovr_bytes": final_ovr_bytes,
            "helper34_bytes": helper34_bytes, "ph_after_retail": ph_after_retail,
            "ph_before_retail": ph_before_retail,
        }

    def test_issue_52_referenced_and_unreferenced_comdats_not_paired_onto_placeholder_owned_rows(self):
        fx = self._issue_52_fixture()
        base_obj = build_coff_obj([])
        head_obj = build_coff_obj([
            {"symbol": "?getThingTemplate@MapObject@@QBEPBVThingTemplate@@XZ",
             "data": fx["get_tt_compiled"], "selection": 1,
             "relocs": [(15, 20, "?friend_getFinalOverride@Overridable@@QAEPAV1@XZ")]},
            {"symbol": "?friend_getFinalOverride@Overridable@@QAEPAV1@XZ",
             "data": fx["final_ovr_bytes"], "selection": 2},
            {"symbol": "?helper34@ThingTemplate@@QAEHXZ",
             "data": fx["helper34_bytes"], "selection": 2},
        ])

        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                base_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=base_obj, source_text=fx["source"])
                head_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=head_obj, source_text=fx["source"])

                owned_by_rva = {int(r["rva"], 16): r for r in head_res["rows"]}
                self.assertEqual(owned_by_rva[fx["rva_get_tt"]]["status"], "MATCH")
                self.assertEqual(owned_by_rva[fx["rva_get_tt"]]["proof"], "proven")
                self.assertEqual(owned_by_rva[fx["rva_ph_before"]]["status"], "MISSING")
                self.assertEqual(owned_by_rva[fx["rva_ph_after"]]["status"], "MISSING")

                self.assertEqual(head_res["rejected_extras"], [])
                accepted_map = {e["symbol"]: e["classification"] for e in head_res["accepted_extras"]}
                self.assertEqual(accepted_map["?friend_getFinalOverride@Overridable@@QAEPAV1@XZ"], "extra_duplicate")
                self.assertEqual(accepted_map["?helper34@ThingTemplate@@QAEHXZ"], "extra_unreferenced")

                counts, rules, hints = compare.reduction(
                    compare.index({fx["tu"]: base_res}),
                    compare.index({fx["tu"]: head_res}),
                )
                self.assertEqual(counts["gained"], 1)
                self.assertEqual(rules, set(), f"Unexpected refusing rules: {rules}, hints={hints}")

    def test_strictness_authored_partial_owned_body_still_refused(self):
        fx = self._issue_52_fixture()
        base_obj = build_coff_obj([])
        # Contributor writes a non-inline function (selection=1, own_body=True) for placeholder row rva_ph_after
        partial_owned = fx["ph_after_retail"][:-2] + b"\x90\x90\xc3"
        head_obj = build_coff_obj([
            {"symbol": "?getThingTemplate@MapObject@@QBEPBVThingTemplate@@XZ",
             "data": fx["get_tt_compiled"], "selection": 1,
             "relocs": [(15, 20, "?friend_getFinalOverride@Overridable@@QAEPAV1@XZ")]},
            {"symbol": "?getLabel@MapObject@@QBEABVAsciiString@@XZ",
             "data": partial_owned, "selection": 1},
            {"symbol": "?friend_getFinalOverride@Overridable@@QAEPAV1@XZ",
             "data": fx["final_ovr_bytes"], "selection": 2},
        ])
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                base_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=base_obj, source_text=fx["source"])
                head_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=head_obj, source_text=fx["source"])
                owned_by_rva = {int(r["rva"], 16): r for r in head_res["rows"]}
                self.assertEqual(owned_by_rva[fx["rva_ph_after"]]["status"], "PARTIAL")
                _, rules, _ = compare.reduction(compare.index({fx["tu"]: base_res}), compare.index({fx["tu"]: head_res}))
                self.assertIn("partial-body", rules)

    def test_strictness_corrupted_known_elsewhere_comdat_still_rejected(self):
        # Even unreferenced ??1TextureAsset (mapped at 0x0017098D) must fail if its body disagrees with retail!
        fx = self._issue_42_fixture()
        base_obj = build_coff_obj([])
        broken_dtor = bytes.fromhex("8b0985c97505e900000000c3")  # jnz instead of jz!
        head_obj = build_coff_obj([
            {"symbol": "?Peek_Vertex_Material@MaterialInfoClass@@QBEPAVVertexMaterialClass@@H@Z",
             "data": fx["peek_bytes"], "selection": 1},
            {"symbol": "??1TextureAsset@@QAE@XZ", "data": broken_dtor, "selection": 2,
             "relocs": [(7, 20, "?ReleaseRef@AssetFactoryBase@@QAEXXZ")]},
        ], externs=["?ReleaseRef@AssetFactoryBase@@QAEXXZ"])
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                base_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=base_obj, source_text=fx["source"])
                head_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=head_obj, source_text=fx["source"])
                self.assertEqual([e["symbol"] for e in head_res["rejected_extras"]], ["??1TextureAsset@@QAE@XZ"])
                _, rules, _ = compare.reduction(compare.index({fx["tu"]: base_res}), compare.index({fx["tu"]: head_res}))
                self.assertIn("unexpected-code", rules)

    def test_strictness_live_unmapped_comdat_rejected_not_mispaired(self):
        # A live (referenced) select-any COMDAT with no retail identity must NOT steal a placeholder owned row,
        # and MUST be rejected as unexpected-code by classify_extras.
        fx = self._issue_52_fixture()
        base_obj = build_coff_obj([])
        head_obj = build_coff_obj([
            {"symbol": "?getThingTemplate@MapObject@@QBEPBVThingTemplate@@XZ",
             "data": fx["get_tt_compiled"], "selection": 1,
             "relocs": [(15, 20, "?unknownInline@OtherClass@@QAEHXZ")]},
            {"symbol": "?unknownInline@OtherClass@@QAEHXZ",
             "data": fx["helper34_bytes"], "selection": 2},
        ])
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                base_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=base_obj, source_text=fx["source"])
                head_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=head_obj, source_text=fx["source"])
                owned_by_rva = {int(r["rva"], 16): r for r in head_res["rows"]}
                self.assertEqual(owned_by_rva[fx["rva_ph_before"]]["status"], "MISSING")
                self.assertEqual([e["symbol"] for e in head_res["rejected_extras"]], ["?unknownInline@OtherClass@@QAEHXZ"])
                _, rules, _ = compare.reduction(compare.index({fx["tu"]: base_res}), compare.index({fx["tu"]: head_res}))
                self.assertIn("unexpected-code", rules)

    def test_strictness_real_owned_order_violation_still_refused(self):
        fx = self._issue_52_fixture()
        base_obj = build_coff_obj([])
        # Emit rva_ph_after BEFORE rva_get_tt in COFF section order!
        head_obj = build_coff_obj([
            {"symbol": "?rva0030DC73@Rva0030DC73@@QBEABVAsciiString@@XZ",
             "data": fx["ph_after_retail"], "selection": 1},
            {"symbol": "?getThingTemplate@MapObject@@QBEPBVThingTemplate@@XZ",
             "data": fx["get_tt_compiled"], "selection": 1,
             "relocs": [(15, 20, "?friend_getFinalOverride@Overridable@@QAEPAV1@XZ")]},
            {"symbol": "?friend_getFinalOverride@Overridable@@QAEPAV1@XZ",
             "data": fx["final_ovr_bytes"], "selection": 2},
        ])
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                base_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=base_obj, source_text=fx["source"])
                head_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=head_obj, source_text=fx["source"])
                self.assertIn("compiled owned function order differs from retail RVA order",
                              head_res["verification_blockers"])
                _, rules, _ = compare.reduction(compare.index({fx["tu"]: base_res}), compare.index({fx["tu"]: head_res}))
                self.assertIn("owned-order", rules)

    def test_step2_exact_byte_collision_does_not_steal_unrelated_row(self):
        # An unreferenced select-any COMDAT whose bytes happen to equal an unwritten owned row
        # or a real-named comdat/icf_fold row must NOT steal that row as a bogus MATCH or MISNAMED.
        fx = self._issue_52_fixture()
        base_obj = build_coff_obj([])
        head_obj = build_coff_obj([
            {"symbol": "?getThingTemplate@MapObject@@QBEPBVThingTemplate@@XZ",
             "data": fx["get_tt_compiled"], "selection": 1,
             "relocs": [(15, 20, "?friend_getFinalOverride@Overridable@@QAEPAV1@XZ")]},
            {"symbol": "?friend_getFinalOverride@Overridable@@QAEPAV1@XZ",
             "data": fx["final_ovr_bytes"], "selection": 2},
            # Unreferenced header COMDAT whose bytes are byte-for-byte identical to unwritten rva_ph_after!
            {"symbol": "?unrelatedInline@OtherHeader@@QAEXXZ",
             "data": fx["ph_after_retail"], "selection": 2},
        ])
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                base_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=base_obj, source_text=fx["source"])
                head_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=head_obj, source_text=fx["source"])
                owned_by_rva = {int(r["rva"], 16): r for r in head_res["rows"]}
                self.assertEqual(owned_by_rva[fx["rva_ph_after"]]["status"], "MISSING")
                accepted_map = {e["symbol"]: e["classification"] for e in head_res["accepted_extras"]}
                self.assertEqual(accepted_map["?unrelatedInline@OtherHeader@@QAEXXZ"], "extra_unreferenced")
                _, rules, hints = compare.reduction(compare.index({fx["tu"]: base_res}), compare.index({fx["tu"]: head_res}))
                self.assertEqual(rules, set(), f"Unexpected refusing rules: {rules}, hints={hints}")

    def test_step2_exact_byte_collision_does_not_misname_expected_row(self):
        fx = self._issue_42_fixture()
        base_obj = build_coff_obj([])
        # Unreferenced header COMDAT whose bytes happen to match GeometryShape::operator= (icf_fold) exactly!
        geom_exact = fx["vdtor_bytes"][:-5] + b"\x90\x90\x5E\x5B\xC3"
        head_obj = build_coff_obj([
            {"symbol": "?Peek_Vertex_Material@MaterialInfoClass@@QBEPAVVertexMaterialClass@@H@Z",
             "data": fx["peek_bytes"], "selection": 1},
            {"symbol": "??_ETextureAsset@@QAEPAXI@Z",
             "data": geom_exact, "selection": 2},
        ])
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                base_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=base_obj, source_text=fx["source"])
                head_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=head_obj, source_text=fx["source"])
                exp_by_rva = {int(r["rva"], 16): r for r in head_res["expected"]}
                self.assertEqual(exp_by_rva[fx["rva_geom_assign"]]["status"], "MISSING")
                accepted_map = {e["symbol"]: e["classification"] for e in head_res["accepted_extras"]}
                self.assertEqual(accepted_map["??_ETextureAsset@@QAEPAXI@Z"], "extra_unreferenced")
                _, rules, hints = compare.reduction(compare.index({fx["tu"]: base_res}), compare.index({fx["tu"]: head_res}))
                self.assertEqual(rules, set(), f"Unexpected refusing rules: {rules}, hints={hints}")

    def test_strictness_broken_expected_comdat_in_same_tu_still_triggers_emitted_row(self):
        fx = self._issue_42_fixture()
        base_obj = build_coff_obj([])
        broken_geom = fx["vdtor_bytes"][:-10] + b"\x90" * 10
        head_obj = build_coff_obj([
            {"symbol": "?Peek_Vertex_Material@MaterialInfoClass@@QBEPAVVertexMaterialClass@@H@Z",
             "data": fx["peek_bytes"], "selection": 1,
             "relocs": [(0, 20, "??4GeometryShape@@QAEAAU0@ABU0@@Z")]},
            {"symbol": "??4GeometryShape@@QAEAAU0@ABU0@@Z",
             "data": broken_geom, "selection": 2},
        ])
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                base_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=base_obj, source_text=fx["source"])
                head_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=head_obj, source_text=fx["source"])
                exp_by_rva = {int(r["rva"], 16): r for r in head_res["expected"]}
                self.assertEqual(exp_by_rva[fx["rva_geom_assign"]]["status"], "PARTIAL")
                _, rules, _ = compare.reduction(compare.index({fx["tu"]: base_res}), compare.index({fx["tu"]: head_res}))
                self.assertIn("emitted-row", rules)

    def _issue_625_fixture(self):
        tu = "src/Test/Issue625.cpp"
        oid = "O0057F41A"
        rva_dtor = 0x1000
        rva_unwritten_a = 0x1100
        rva_unwritten_b = 0x1200
        rva_target = 0x1300
        rva_shared_unwind = 0x2000   # lower position: multi-parent shared unwind (unwritten parents)
        rva_single_unwind = 0x2010   # lower position: single-parent unwind (unwritten parent)
        rva_target_unwind = 0x2020   # target's own byte-identical unwind funclet

        # Shared 8-byte unwind funclet: `lea ecx, [ebp-0x10]; jmp rel32` -> rva_dtor
        def make_unwind(at_rva):
            rel = (rva_dtor - (at_rva + 8)) & 0xFFFFFFFF
            return b"\x8D\x4D\xF0\xE9" + struct.pack("<I", rel)

        dtor_bytes = b"\xC3"
        unwritten_a_bytes = b"\x55\x8B\xEC\x33\xC0\x5D\xC3"
        unwritten_b_bytes = b"\x55\x8B\xEC\x33\xC0\x40\x5D\xC3"
        target_bytes = b"\x55\x8B\xEC\x51\x59\x5D\xC3"
        unwind_shared_retail = make_unwind(rva_shared_unwind)
        unwind_single_retail = make_unwind(rva_single_unwind)
        unwind_target_retail = make_unwind(rva_target_unwind)
        unwind_obj = b"\x8D\x4D\xF0\xE9\x00\x00\x00\x00"

        pe = make_pe_layout(0x1000, [
            (rva_dtor, dtor_bytes),
            (rva_unwritten_a, unwritten_a_bytes),
            (rva_unwritten_b, unwritten_b_bytes),
            (rva_target, target_bytes),
            (rva_shared_unwind, unwind_shared_retail),
            (rva_single_unwind, unwind_single_retail),
            (rva_target_unwind, unwind_target_retail),
        ])
        rows = [
            make_row(rva_dtor, len(dtor_bytes), "owned", "??1AsciiString@@QAE@XZ", "OOTHER"),
            make_row(rva_unwritten_a, len(unwritten_a_bytes), "owned", "?UnwrittenA@AptMpClans@@QAEXXZ", oid),
            make_row(rva_unwritten_b, len(unwritten_b_bytes), "owned", "?UnwrittenB@AptMpClans@@QAEXXZ", oid),
            make_row(rva_target, len(target_bytes), "owned", "?Delete@AptMpClans@@QAEXXZ", oid),
            make_row(rva_shared_unwind, 8, "unwind", "$L1458", oid,
                     parent=None, parent_rvas=f"0x{rva_unwritten_a:08X};0x{rva_unwritten_b:08X}"),
            make_row(rva_single_unwind, 8, "unwind", "$L1459", oid,
                     parent=rva_unwritten_a, parent_rvas=f"0x{rva_unwritten_a:08X}"),
            make_row(rva_target_unwind, 8, "unwind", "$L1460", oid,
                     parent=rva_target, parent_rvas=f"0x{rva_target:08X}"),
        ]
        source = (
            f"// FUNCTION: BFME2 0x{rva_unwritten_a:08X} size={len(unwritten_a_bytes)} name=?UnwrittenA@AptMpClans@@QAEXXZ\n"
            f"// FUNCTION: BFME2 0x{rva_unwritten_b:08X} size={len(unwritten_b_bytes)} name=?UnwrittenB@AptMpClans@@QAEXXZ\n"
            f"// FUNCTION: BFME2 0x{rva_target:08X} size={len(target_bytes)} name=?Delete@AptMpClans@@QAEXXZ\n"
        )
        return {
            "tu": tu, "oid": oid, "pe": pe, "rows": rows, "source": source,
            "rva_unwritten_a": rva_unwritten_a, "rva_target": rva_target,
            "rva_shared_unwind": rva_shared_unwind,
            "rva_single_unwind": rva_single_unwind,
            "rva_target_unwind": rva_target_unwind,
            "unwritten_a_bytes": unwritten_a_bytes,
            "target_bytes": target_bytes,
            "unwind_obj": unwind_obj,
        }

    def test_issue_625_unwritten_eh_rows_do_not_steal_paired_function_funclet(self):
        fx = self._issue_625_fixture()
        base_obj = build_coff_obj([])
        head_obj = build_coff_obj(
            [
                # Section 1: paired parent Delete (COMDAT NODUPLICATES)
                {"symbol": "?Delete@AptMpClans@@QAEXXZ", "data": fx["target_bytes"], "selection": 1},
                # Section 2: Delete's associative unwind funclet (matches all 3 unwind rows by bytes!)
                {"name": ".text$x", "symbol": "$L9999", "data": fx["unwind_obj"],
                 "selection": 5, "assoc_section": 1, "storage": 3,
                 "relocs": [(4, 20, "??1AsciiString@@QAE@XZ")]},
            ],
            externs=["??1AsciiString@@QAE@XZ"],
        )
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                base_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=base_obj, source_text=fx["source"])
                head_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=head_obj, source_text=fx["source"])
                exp_by_rva = {int(r["rva"], 16): r for r in head_res["expected"]}
                self.assertEqual(exp_by_rva[fx["rva_shared_unwind"]]["status"], "MISSING")
                self.assertEqual(exp_by_rva[fx["rva_single_unwind"]]["status"], "MISSING")
                self.assertEqual(exp_by_rva[fx["rva_target_unwind"]]["status"], "MATCH")
                self.assertEqual(exp_by_rva[fx["rva_target_unwind"]]["symbol"], "$L9999")
                _, rules, hints = compare.reduction(compare.index({fx["tu"]: base_res}), compare.index({fx["tu"]: head_res}))
                self.assertEqual(rules, set(), f"Unexpected refusing rules: {rules}, hints={hints}")

    def test_issue_625_multi_parent_shared_unwind_pairs_to_paired_parent_root(self):
        fx = self._issue_625_fixture()
        base_obj = build_coff_obj([])
        head_obj = build_coff_obj(
            [
                # Section 1: paired Delete
                {"symbol": "?Delete@AptMpClans@@QAEXXZ", "data": fx["target_bytes"], "selection": 1},
                # Section 2: Delete's own associative unwind
                {"name": ".text$x", "symbol": "$L9001", "data": fx["unwind_obj"],
                 "selection": 5, "assoc_section": 1, "storage": 3,
                 "relocs": [(4, 20, "??1AsciiString@@QAE@XZ")]},
                # Section 3: paired UnwrittenA (one of the two parents of rva_shared_unwind)
                {"symbol": "?UnwrittenA@AptMpClans@@QAEXXZ", "data": fx["unwritten_a_bytes"], "selection": 1},
                # Section 4: UnwrittenA's associative unwind
                {"name": ".text$x", "symbol": "$L9002", "data": fx["unwind_obj"],
                 "selection": 5, "assoc_section": 3, "storage": 3,
                 "relocs": [(4, 20, "??1AsciiString@@QAE@XZ")]},
            ],
            externs=["??1AsciiString@@QAE@XZ"],
        )
        eh_parents = {
            f"0x{fx['rva_shared_unwind']:08X}": [{"parent": f"0x{fx['rva_unwritten_a']:08X}"}],
        }
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                head_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"],
                                             rows=fx["rows"], pe_bytes=fx["pe"], obj_bytes=head_obj,
                                             source_text=fx["source"], eh_parents=eh_parents)
                exp_by_rva = {int(r["rva"], 16): r for r in head_res["expected"]}
                # Delete's funclet pairs ONLY to Delete's row, while UnwrittenA's funclet pairs to UnwrittenA's rows
                self.assertEqual(exp_by_rva[fx["rva_target_unwind"]]["status"], "MATCH")
                self.assertEqual(exp_by_rva[fx["rva_target_unwind"]]["symbol"], "$L9001")
                self.assertEqual(exp_by_rva[fx["rva_shared_unwind"]]["status"], "MATCH")
                self.assertEqual(exp_by_rva[fx["rva_shared_unwind"]]["symbol"], "$L9002")

    def test_issue_1531_identical_funclets_pair_in_layout_order(self):
        # VC7.1 lists a function's $L labels highest number first, the reverse of their place in .text$x. Retail keeps
        # the compiled layout, so byte-identical funclets must pair with the unwind rows in layout order.
        tu = "src/Test/Issue1531.cpp"
        oid = "O00001531"
        rva_dtor = 0x1000
        rva_parent = 0x1300
        rva_first = 0x2000
        rva_second = 0x2008

        def make_unwind(at_rva):
            return b"\x8D\x4D\xF0\xE9" + struct.pack("<I", (rva_dtor - (at_rva + 8)) & 0xFFFFFFFF)

        parent_bytes = b"\x55\x8B\xEC\x51\x59\x5D\xC3"
        pe = make_pe_layout(0x1000, [
            (rva_dtor, b"\xC3"),
            (rva_parent, parent_bytes),
            (rva_first, make_unwind(rva_first)),
            (rva_second, make_unwind(rva_second)),
        ])
        rows = [
            make_row(rva_dtor, 1, "owned", "??1AsciiString@@QAE@XZ", "OOTHER"),
            make_row(rva_parent, len(parent_bytes), "owned", "?Parent@Issue1531@@QAEXXZ", oid),
            make_row(rva_first, 8, "unwind", "$L30397", oid, parent=rva_parent, parent_rvas=f"0x{rva_parent:08X}"),
            make_row(rva_second, 8, "unwind", "$L30398", oid, parent=rva_parent, parent_rvas=f"0x{rva_parent:08X}"),
        ]
        source = f"// FUNCTION: BFME2 0x{rva_parent:08X} size={len(parent_bytes)} name=?Parent@Issue1531@@QAEXXZ\n"
        unwind_obj = b"\x8D\x4D\xF0\xE9\x00\x00\x00\x00"
        obj = build_coff_obj(
            [
                {"symbol": "?Parent@Issue1531@@QAEXXZ", "data": parent_bytes, "selection": 1},
                # One .text$x section: $L101 at offset 0, $L102 at offset 8, listed highest number first.
                {"name": ".text$x", "symbols": [("$L102", 8), ("$L101", 0)], "data": unwind_obj * 2,
                 "selection": 5, "assoc_section": 1, "storage": 3,
                 "relocs": [(4, 20, "??1AsciiString@@QAE@XZ"), (12, 20, "??1AsciiString@@QAE@XZ")]},
            ],
            externs=["??1AsciiString@@QAE@XZ"],
        )
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                res, _ = run_judge_case(judge, self.tmp, tu=tu, object_id=oid, rows=rows, pe_bytes=pe,
                                        obj_bytes=obj, source_text=source)
                exp_by_rva = {int(r["rva"], 16): r for r in res["expected"]}
                self.assertEqual(exp_by_rva[rva_first]["symbol"], "$L101")
                self.assertEqual(exp_by_rva[rva_second]["symbol"], "$L102")

    def test_issue_1496_unproven_callee_binding_does_not_stick(self):
        # A walk that ends unproven must not leave bindings that later walks have to agree with. The first walk binds
        # the callee where its extent differs (SkirmishAI: an emitted ??_G binds ~pair to a 77-byte destructor); the
        # second proves it elsewhere and must not fail with "inconsistent relocation binding".
        tu = "src/Test/Issue1496Bind.cpp"
        oid = "O00014961"
        rva_big = 0x1000
        rva_small = 0x1100
        rva_first = 0x1200
        rva_second = 0x1300
        pair_dtor = "??1?$pair@$$CBVAsciiString@@H@_STL@@QAE@XZ"
        first = "?Release@Issue1496Holder@@QAEXXZ"
        second = "?Clear@Issue1496Holder@@QAEXXZ"

        def call_ret(at_rva, target):
            return b"\xE8" + struct.pack("<i", target - (at_rva + 5)) + b"\xC3"

        pe = make_pe_layout(0x1000, [
            (rva_big, b"\x33\xC0\x90\xC3"),
            (rva_small, b"\xC3"),
            (rva_first, call_ret(rva_first, rva_big)),
            (rva_second, call_ret(rva_second, rva_small)),
        ])
        rows = [
            make_row(rva_big, 4, "owned", "??1Rva00001000@@UAE@XZ", "OOTHER"),
            make_row(rva_small, 1, "owned", "??1Rva00001100@@QAE@XZ", "OOTHER"),
            make_row(rva_first, 6, "owned", first, oid),
            make_row(rva_second, 6, "owned", second, oid),
        ]
        source = "".join(f"// FUNCTION: BFME2 0x{rva:08X} size=6 name={name}\n"
                         for rva, name in ((rva_first, first), (rva_second, second)))
        call = b"\xE8\x00\x00\x00\x00\xC3"
        obj = build_coff_obj([
            {"symbol": first, "data": call, "selection": 1, "relocs": [(1, 20, pair_dtor)]},
            {"symbol": second, "data": call, "selection": 1, "relocs": [(1, 20, pair_dtor)]},
            {"symbol": pair_dtor, "data": b"\xC3", "selection": 2},
        ])
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                res, _ = run_judge_case(judge, self.tmp, tu=tu, object_id=oid, rows=rows, pe_bytes=pe,
                                        obj_bytes=obj, source_text=source)
                by_rva = {int(r["rva"], 16): r for r in res["rows"]}
                checks = {rva: r["relocation_check"] for rva, r in by_rva.items()}
                self.assertEqual(checks[rva_first]["status"], "UNVERIFIED_RELOCATION")
                self.assertIn("dependency: callee code extent 1 != retail 4", checks[rva_first]["why"])
                self.assertEqual(checks[rva_second]["status"], "MATCH", checks[rva_second].get("why"))
                self.assertEqual(by_rva[rva_second]["proof"], "proven")

    def test_issue_1496_folded_parent_funcinfo_in_verified_function_group(self):
        # The map row accepts two names that the unit compiles as separate COMDATs (dx8vertexbuffer ~WriteLockClass and
        # ~AppendLockClass). The handler, its FuncInfo and the unwind map are checked against the COMDAT group of the
        # function the walk verified there, as code() already does for the handler.
        tu = "src/Test/Issue1496Frame.cpp"
        oid = "O00014962"
        base = 0x00400000
        rva_parent = 0x1000
        rva_handler = 0x1100
        rva_unwind = 0x1200
        rva_funcinfo = 0x1300
        rva_unwind_map = rva_funcinfo + 28
        verified = "??1WriteLockClass@Issue1496Buffer@@QAE@XZ"
        other = "??1AppendLockClass@Issue1496Buffer@@QAE@XZ"
        handler = "__ehhandler$" + verified

        def funcinfo(unwind_map_va):
            return struct.pack("<7I", 0x19930520, 1, unwind_map_va, 0, 0, 0, 0)

        unwind_bytes = b"\x8D\x4D\xF0\xC3"
        pe = make_pe_layout(0x1000, [
            (rva_parent, b"\x68" + struct.pack("<I", base + rva_handler) + b"\xC3"),
            (rva_handler, b"\xB8" + struct.pack("<I", base + rva_funcinfo) + b"\xC3"),
            (rva_unwind, unwind_bytes),
            (rva_funcinfo, funcinfo(base + rva_unwind_map) + struct.pack("<iI", -1, base + rva_unwind)),
        ])
        parents = f"0x{rva_parent:08X}"
        rows = [
            make_row(rva_parent, 6, "owned", verified, oid, accepted=[verified, other]),
            make_row(rva_handler, 6, "ehhandler", handler, oid, parent=rva_parent, parent_rvas=parents),
            make_row(rva_unwind, 4, "unwind", "$L100", oid, parent=rva_parent, parent_rvas=parents),
        ]
        source = f"// FUNCTION: BFME2 0x{rva_parent:08X} size=6 name={verified}\n"
        obj = build_coff_obj(
            [
                {"symbol": verified, "data": b"\x68\x00\x00\x00\x00\xC3", "selection": 1,
                 "relocs": [(1, 6, handler)]},
                {"symbol": other, "data": b"\xC3", "selection": 1},
                {"name": ".text$x", "symbols": [("$L100", 0), (handler, 4)],
                 "data": unwind_bytes + b"\xB8\x00\x00\x00\x00\xC3", "selection": 5, "assoc_section": 1,
                 "storage": 3, "relocs": [(5, 6, "$T100")]},
                {"name": ".xdata$x", "symbols": [("$T100", 0), ("$T101", 28)],
                 "data": funcinfo(0) + struct.pack("<iI", -1, 0), "selection": 5, "assoc_section": 1,
                 "storage": 3, "symbol_type": 0, "characteristics": 0x40300040,
                 "relocs": [(8, 6, "$T101"), (32, 6, "$L100")]},
            ],
        )
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                res, _ = run_judge_case(judge, self.tmp, tu=tu, object_id=oid, rows=rows, pe_bytes=pe,
                                        obj_bytes=obj, source_text=source)
                row = next(r for r in res["rows"] if int(r["rva"], 16) == rva_parent)
                check = row["relocation_check"]
                self.assertEqual(check["status"], "MATCH", check.get("why"))
                self.assertEqual(row["proof"], "proven")
                kinds = {p["kind"] for p in check["proofs"]}
                self.assertIn("funcinfo", kinds)
                self.assertIn("unwind-map", kinds)

    def test_issue_1747_unreferenced_o2_comdat_kept_in_earlier_o1_unit(self):
        # Issue #1747: an /O2 unit that inlines an external SELECT_ANY COMDAT whose unique retail copy sits strictly
        # earlier in an /O1 unit emits an unreferenced /O2 copy with different bytes/extent. Accept it uncredited,
        # while failing closed on default /O1 units, referenced copies, later owners, align=A (/O2) owners,
        # non-SELECT_ANY/static copies, and icf_fold/unknown owners.
        tu = "src/Test/Issue1747Mesh.cpp"
        oid = "O0015A040"
        owner_tu = "src/Test/Issue1747Tree.cpp"
        owner_oid = "O000EA1DB"
        rva_owner_early = 0x1000
        rva_owned = 0x2000
        rva_owner_late = 0x3000
        sym_color = "?Convert_Color@DXWrapper@@SA?AVVector4@@I@Z"
        sym_owned = "?Post_Load_Process@MeshMatDescClass@@QAEX_NPAVMeshModelClass@@@Z"
        owned_bytes = b"\x55\x8B\xEC\x5D\xC3"
        owned_calling_color = b"\xE8\x00\x00\x00\x00\xC3"
        retail_o1_copy = b"\x55\x8B\xEC\x33\xC0\x5D\xC3"
        compiled_o2_copy = b"\x33\xC0\x90\x90\xC3"

        pe = make_pe_layout(0x1000, [
            (rva_owner_early, retail_o1_copy),
            (rva_owned, owned_bytes),
            (rva_owner_late, retail_o1_copy),
        ])
        base_obj = build_coff_obj([])

        cases = [
            # (label, cl_line, owner_rva, owner_fp, owner_role, owner_id, referenced, selection, storage, expect_accept)
            ("o2_unref_earlier_o1_align_u", "// cl: /O2\n", rva_owner_early, "align=U;ehform=EH_prolog", "owned", owner_oid, False, 2, 2, True),
            ("o2_sse_unref_earlier_empty_fp", "// cl: /O2 /G7 /arch:SSE\n", rva_owner_early, "", "owned", owner_oid, False, 2, 2, True),
            ("default_o1_rejected", "", rva_owner_early, "align=U", "owned", owner_oid, False, 2, 2, False),
            ("explicit_o1_rejected", "// cl: /O1 /G7 /arch:SSE\n", rva_owner_early, "align=U", "owned", owner_oid, False, 2, 2, False),
            ("referenced_in_o2_rejected", "// cl: /O2\n", rva_owner_early, "align=U", "owned", owner_oid, True, 2, 2, False),
            ("same_o2_align_a_owner_rejected", "// cl: /O2\n", rva_owner_early, "align=A;ehform=inline", "owned", owner_oid, False, 2, 2, False),
            ("later_owner_rejected", "// cl: /O2\n", rva_owner_late, "align=U", "owned", owner_oid, False, 2, 2, False),
            ("noduplicates_rejected", "// cl: /O2\n", rva_owner_early, "align=U", "owned", owner_oid, False, 1, 2, False),
            ("static_storage_rejected", "// cl: /O2\n", rva_owner_early, "align=U", "owned", owner_oid, False, 2, 3, False),
            ("icf_fold_unknown_rejected", "// cl: /O2\n", rva_owner_early, "align=U", "icf_fold", "unknown", False, 2, 2, False),
        ]

        for variant, judge in self.judges.items():
            for label, cl_line, o_rva, o_fp, o_role, o_id, referenced, sel, stor, expect_accept in cases:
                with self.subTest(variant=variant, case=label):
                    if referenced:
                        pe_case = make_pe_layout(0x1000, [
                            (rva_owner_early, retail_o1_copy),
                            (rva_owned, b"\xE8" + struct.pack("<i", o_rva - (rva_owned + 5)) + b"\xC3"),
                            (rva_owner_late, retail_o1_copy),
                        ])
                        owned_spec = {"symbol": sym_owned, "data": owned_calling_color, "selection": 1,
                                      "relocs": [(1, 20, sym_color)]}
                        owned_len = len(owned_calling_color)
                    else:
                        pe_case = pe
                        owned_spec = {"symbol": sym_owned, "data": owned_bytes, "selection": 1}
                        owned_len = len(owned_bytes)

                    rows = [
                        make_row(o_rva, len(retail_o1_copy), o_role, sym_color, o_id),
                        make_row(rva_owned, owned_len, "owned", sym_owned, oid),
                    ]
                    objects = [
                        {"object_id": owner_oid, "tu": owner_tu, "flag_profile": o_fp,
                         "text_ranges": f"0x{o_rva:08X}-0x{o_rva + len(retail_o1_copy):08X}"},
                        {"object_id": oid, "tu": tu, "flag_profile": "align=A;ehform=inline",
                         "text_ranges": f"0x{rva_owned:08X}-0x{rva_owned + owned_len:08X}"},
                    ]
                    source = f"{cl_line}// FUNCTION: BFME2 0x{rva_owned:08X} size={owned_len} name={sym_owned}\n"
                    head_obj = build_coff_obj([
                        owned_spec,
                        {"symbol": sym_color, "data": compiled_o2_copy, "selection": sel, "storage": stor},
                    ])
                    base_res, _ = run_judge_case(judge, self.tmp, tu=tu, object_id=oid, rows=rows,
                                                 pe_bytes=pe_case, obj_bytes=base_obj, source_text=source,
                                                 objects=objects)
                    head_res, _ = run_judge_case(judge, self.tmp, tu=tu, object_id=oid, rows=rows,
                                                 pe_bytes=pe_case, obj_bytes=head_obj, source_text=source,
                                                 objects=objects)
                    counts, rules, hints = compare.reduction(compare.index({tu: base_res}),
                                                             compare.index({tu: head_res}))
                    self.assertEqual(counts["gained"], 1)
                    if expect_accept:
                        self.assertEqual(head_res["rejected_extras"], [], f"{label}: {head_res['rejected_extras']}")
                        self.assertTrue(head_res["object_verified"])
                        acc = {e["symbol"]: e for e in head_res["accepted_extras"]}
                        self.assertEqual(acc[sym_color]["classification"], "extra_unreferenced_kept_elsewhere")
                        self.assertIs(acc[sym_color]["credited"], False)
                        self.assertEqual(rules, set(), f"{label}: rules={rules}, hints={hints}")
                    else:
                        self.assertEqual([e["symbol"] for e in head_res["rejected_extras"]], [sym_color])
                        self.assertIn("unexpected-code", rules)
    def test_issue_2208_initializer_proves_when_global_parent_is_proven(self):
        # File-scope static initializer (_$E1 in .CRT$XCU, e.g. GadgetListBox doubleClickTime) must reach MATCH when
        # its global parent is proven in symbols.json, and stay UNVERIFIED_RELOCATION when that global is unproven.
        tu = "src/Test/Issue2208Init.cpp"
        oid = "O00022080"
        base = 0x00400000
        rva_fn = 0x1000
        rva_init = 0x1100
        rva_xcu = 0x1200
        rva_global = 0x1300
        fn_name = "?GadgetInput@Issue2208@@YAXH@Z"
        glob_name = "?doubleClickTime@@3IA"
        # fn: mov eax, [global]; ret (6 bytes)
        fn_retail = b"\xA1" + struct.pack("<I", base + rva_global) + b"\xC3"
        fn_obj = b"\xA1\x00\x00\x00\x00\xC3"
        # init: mov [global], eax; ret (6 bytes)
        init_retail = b"\xA3" + struct.pack("<I", base + rva_global) + b"\xC3"
        init_obj = b"\xA3\x00\x00\x00\x00\xC3"
        pe = make_pe_layout(0x1000, [
            (rva_fn, fn_retail),
            (rva_init, init_retail),
            (rva_xcu, struct.pack("<I", base + rva_init)),
            (rva_global, b"\x00\x00\x00\x00"),
        ])
        rows = [
            make_row(rva_fn, len(fn_retail), "owned", fn_name, oid),
            make_row(rva_init, len(init_retail), "initializer", "_$E1", oid, parent=rva_global,
                     evidence=f"X:.CRT$XC slot 0x{rva_xcu:08X};X:global-by-store"),
        ]
        objects = [{"object_id": oid, "tu": tu, "xcu_slots": f"0x{rva_xcu:08X}"}]
        source = f"// FUNCTION: BFME2 0x{rva_fn:08X} size={len(fn_retail)} name={fn_name}\n"
        base_obj = build_coff_obj([])
        head_obj = build_coff_obj([
            {"symbol": fn_name, "data": fn_obj, "selection": 1, "relocs": [(1, 6, glob_name)]},
            {"symbol": "_$E1", "data": init_obj, "selection": 1, "storage": 3, "relocs": [(1, 6, glob_name)]},
            {"name": ".CRT$XCU", "symbol": "$S1", "data": b"\x00\x00\x00\x00", "selection": 0, "storage": 3,
             "symbol_type": 0, "characteristics": 0x40300040, "relocs": [(0, 6, "_$E1")]},
            {"name": ".bss", "symbol": glob_name, "data": b"\x00\x00\x00\x00", "selection": 0, "storage": 3,
             "symbol_type": 0, "characteristics": 0xC0300080},
        ])
        proven_syms = {glob_name: {"candidates": [{"rva": f"0x{rva_global:08X}", "kind": "data", "proven": True, "evidence_class": "R", "scope": oid}]}}
        unproven_syms = {glob_name: {"candidates": [{"rva": f"0x{rva_global:08X}", "kind": "data", "proven": False, "evidence_class": "H"}]}}
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant, case="proven"):
                base_res, _ = run_judge_case(judge, self.tmp, tu=tu, object_id=oid, rows=rows, pe_bytes=pe,
                                             obj_bytes=base_obj, source_text=source, objects=objects, symbols=proven_syms)
                head_res, _ = run_judge_case(judge, self.tmp, tu=tu, object_id=oid, rows=rows, pe_bytes=pe,
                                             obj_bytes=head_obj, source_text=source, objects=objects, symbols=proven_syms)
                exp = next(r for r in head_res["expected"] if int(r["rva"], 16) == rva_init)
                self.assertEqual(exp["status"], "MATCH", exp)
                self.assertIn("global-parent", {p["kind"] for p in exp["relocation_check"]["proofs"]})
                _, rules, hints = compare.reduction(compare.index({tu: base_res}), compare.index({tu: head_res}))
                self.assertEqual(rules, set(), f"Unexpected refusing rules: {rules}, hints={hints}")
            with self.subTest(variant=variant, case="unproven"):
                head_res, _ = run_judge_case(judge, self.tmp, tu=tu, object_id=oid, rows=rows, pe_bytes=pe,
                                             obj_bytes=head_obj, source_text=source, objects=objects, symbols=unproven_syms)
                exp = next(r for r in head_res["expected"] if int(r["rva"], 16) == rva_init)
                self.assertEqual(exp["status"], "UNVERIFIED_RELOCATION", exp)
                self.assertIn("named data has no proven identity", exp["why"])

    def test_issue_2208_local_static_terminator_proves_exclusively(self):
        # Function-local static with an atexit terminator (W3DVolumetricShadow::RenderDynamicMeshVolume): when the
        # local static is referenced only by its owning function and its atexit terminator, both the function and
        # terminator prove; an extra foreign referrer keeps both fail-closed (UNVERIFIED_RELOCATION).
        tu = "src/Test/Issue2208Term.cpp"
        oid = "O00022081"
        base = 0x00400000
        rva_fn = 0x1000
        rva_atexit = 0x1080
        rva_dtor = 0x10C0
        rva_term = 0x1100
        rva_local = 0x1200
        fn_name = "?RenderDynamic@Issue2208Shadow@@QAEXXZ"
        local_name = f"?mySet@?1?{fn_name}@4HA"
        atexit_name = "_atexit"
        dtor_name = "??1Issue2208Set@@QAE@XZ"
        # fn: mov ecx, local; push term; call atexit; pop ecx; ret (17 bytes)
        fn_retail = (
            b"\xB9" + struct.pack("<I", base + rva_local) +
            b"\x68" + struct.pack("<I", base + rva_term) +
            b"\xE8" + struct.pack("<i", rva_atexit - (rva_fn + 15)) +
            b"\x59\xC3"
        )
        fn_obj = b"\xB9\x00\x00\x00\x00\x68\x00\x00\x00\x00\xE8\x00\x00\x00\x00\x59\xC3"
        # term: mov ecx, local; jmp dtor (10 bytes)
        term_retail = b"\xB9" + struct.pack("<I", base + rva_local) + b"\xE9" + struct.pack("<i", rva_dtor - (rva_term + 10))
        term_obj = b"\xB9\x00\x00\x00\x00\xE9\x00\x00\x00\x00"
        pe = make_pe_layout(0x1000, [
            (rva_fn, fn_retail),
            (rva_atexit, b"\xC3"),
            (rva_dtor, b"\xC3"),
            (rva_term, term_retail),
            (rva_local, b"\x00\x00\x00\x00"),
        ])
        rows = [
            make_row(rva_fn, len(fn_retail), "owned", fn_name, oid),
            make_row(rva_atexit, 1, "owned", atexit_name, "OCRT"),
            make_row(rva_dtor, 1, "owned", dtor_name, "OOTHER"),
            make_row(rva_term, len(term_retail), "terminator", f"?rva{rva_term:08X}@@YAXXZ", oid,
                     parent=rva_local, evidence=f"X:atexit-registered-by 0x{rva_fn:08X};X:global-by-this"),
        ]
        source = f"// FUNCTION: BFME2 0x{rva_fn:08X} size={len(fn_retail)} name={fn_name}\n"
        base_obj = build_coff_obj([])
        head_obj = build_coff_obj(
            [
                {"symbol": fn_name, "data": fn_obj, "selection": 1,
                 "relocs": [(1, 6, local_name), (6, 6, "_$E3"), (11, 20, atexit_name)]},
                {"symbol": "_$E3", "data": term_obj, "selection": 1, "storage": 3,
                 "relocs": [(1, 6, local_name), (6, 20, dtor_name)]},
                {"name": ".bss", "symbol": local_name, "data": b"\x00\x00\x00\x00", "selection": 0, "storage": 3,
                 "symbol_type": 0, "characteristics": 0xC0300080},
            ],
            externs=[atexit_name, dtor_name],
        )
        exclusive_di = [{"rva": f"0x{rva_local:08X}", "size": "4", "section": ".bss",
                         "referenced_by_rvas": f"0x{rva_fn:08X},0x{rva_term:08X}"}]
        shared_di = [{"rva": f"0x{rva_local:08X}", "size": "4", "section": ".bss",
                      "referenced_by_rvas": f"0x{rva_fn:08X},0x{rva_term:08X},0x00009999"}]
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant, case="exclusive"):
                base_res, _ = run_judge_case(judge, self.tmp, tu=tu, object_id=oid, rows=rows, pe_bytes=pe,
                                             obj_bytes=base_obj, source_text=source, data_items=exclusive_di)
                head_res, _ = run_judge_case(judge, self.tmp, tu=tu, object_id=oid, rows=rows, pe_bytes=pe,
                                             obj_bytes=head_obj, source_text=source, data_items=exclusive_di)
                owned = next(r for r in head_res["rows"] if int(r["rva"], 16) == rva_fn)
                exp = next(r for r in head_res["expected"] if int(r["rva"], 16) == rva_term)
                self.assertEqual(owned["status"], "MATCH")
                self.assertEqual(owned["proof"], "proven", owned)
                self.assertEqual(exp["status"], "MATCH", exp)
                self.assertIn("global-parent", {p["kind"] for p in exp["relocation_check"]["proofs"]})
                _, rules, hints = compare.reduction(compare.index({tu: base_res}), compare.index({tu: head_res}))
                self.assertEqual(rules, set(), f"Unexpected refusing rules: {rules}, hints={hints}")
            with self.subTest(variant=variant, case="foreign_ref_rejected"):
                head_res, _ = run_judge_case(judge, self.tmp, tu=tu, object_id=oid, rows=rows, pe_bytes=pe,
                                             obj_bytes=head_obj, source_text=source, data_items=shared_di)
                owned = next(r for r in head_res["rows"] if int(r["rva"], 16) == rva_fn)
                exp = next(r for r in head_res["expected"] if int(r["rva"], 16) == rva_term)
                self.assertEqual(owned["proof"], "unproven")
                self.assertEqual(exp["status"], "UNVERIFIED_RELOCATION", exp)
                self.assertIn("exclusive parent-reference evidence", exp["why"])
    def _issue_2193_fixture(self):
        # The unit calls a select-any inline with its own EH handler. Every handler stub is byte-identical once its
        # FuncInfo operand is masked, so the inline's live handler matches the handler rows of the unit's unwritten
        # functions P and Q by bytes (part_buf.cpp: ShareBufferClass's handler onto ParticleBufferClass's).
        tu = "src/Test/Issue2193.cpp"
        oid = "O00021930"
        base = 0x00400000
        rva_caller, rva_inline, rva_p, rva_q, rva_hp, rva_hq = 0x1000, 0x1100, 0x1200, 0x1280, 0x1300, 0x1340
        caller = "?Render@Issue2193Buffer@@QAEXXZ"
        inline = "??1Issue2193ModuleData@@UAE@XZ"
        p_name = "??0Issue2193Buffer@@QAE@ABV0@@Z"
        q_name = "??0Issue2193Buffer@@QAE@H@Z"
        rows = [
            make_row(rva_caller, 6, "owned", caller, oid),
            make_row(rva_inline, 1, "comdat", inline, "OOTHER"),
            make_row(rva_p, 6, "owned", p_name, oid),
            make_row(rva_q, 6, "owned", q_name, oid),
            make_row(rva_hp, 6, "ehhandler", "__ehhandler$" + p_name, oid, parent=rva_p, parent_rvas=f"0x{rva_p:08X}"),
            make_row(rva_hq, 6, "ehhandler", "__ehhandler$" + q_name, oid, parent=rva_q, parent_rvas=f"0x{rva_q:08X}"),
        ]
        pe = make_pe_layout(0x1000, [
            (rva_caller, b"\xE8" + struct.pack("<i", rva_inline - (rva_caller + 5)) + b"\xC3"),
            (rva_inline, b"\xC3"),
            (rva_p, b"\x68" + struct.pack("<I", base + rva_hp) + b"\xC3"),
            (rva_q, b"\x68" + struct.pack("<I", base + rva_hq) + b"\xC3"),
            (rva_hp, b"\xB8" + struct.pack("<I", base + 0x1400) + b"\xC3"),
            (rva_hq, b"\xB8" + struct.pack("<I", base + 0x1420) + b"\xC3"),
            (0x1400, struct.pack("<7I", 0x19930520, 0, 0, 0, 0, 0, 0)),
        ])
        source = "".join(f"// FUNCTION: BFME2 0x{rva:08X} size=6 name={name}\n"
                         for rva, name in ((rva_caller, caller), (rva_p, p_name), (rva_q, q_name)))
        unit = [
            {"symbol": caller, "data": b"\xE8\x00\x00\x00\x00\xC3", "selection": 1, "relocs": [(1, 20, inline)]},
            {"symbol": inline, "data": b"\xC3", "selection": 2},
            {"name": ".text$x", "symbol": "__ehhandler$" + inline, "data": b"\xB8\x00\x00\x00\x00\xC3",
             "selection": 5, "assoc_section": 2, "storage": 3, "relocs": [(1, 6, "$T200")]},
        ]
        written_p = [
            {"symbol": p_name, "data": b"\x68\x00\x00\x00\x00\xC3", "selection": 1,
             "relocs": [(1, 6, "__ehhandler$" + p_name)]},
            {"name": ".text$x", "symbol": "__ehhandler$" + p_name, "data": b"\xB8\x00\x00\x00\x00\xC3",
             "selection": 5, "assoc_section": 4, "storage": 3, "relocs": [(1, 6, "$T300")]},
            {"name": ".xdata$x", "symbol": "$T300", "data": struct.pack("<7I", 0x19930520, 0, 0, 0, 0, 0, 0),
             "selection": 5, "assoc_section": 4, "storage": 3, "symbol_type": 0, "characteristics": 0x40300040},
        ]
        return {"tu": tu, "oid": oid, "pe": pe, "rows": rows, "source": source, "inline": inline,
                "p_name": p_name, "rva_hp": rva_hp, "rva_hq": rva_hq,
                "base_obj": build_coff_obj(unit, externs=["$T200"]),
                "head_obj": build_coff_obj(unit + written_p, externs=["$T200"])}

    def test_issue_2193_live_comdat_handler_not_paired_onto_unwritten_parents_handler(self):
        fx = self._issue_2193_fixture()
        stray = "__ehhandler$" + fx["inline"]
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"], rows=fx["rows"],
                                        pe_bytes=fx["pe"], obj_bytes=fx["base_obj"], source_text=fx["source"])
                exp_by_rva = {int(r["rva"], 16): r for r in res["expected"]}
                for rva in (fx["rva_hp"], fx["rva_hq"]):
                    self.assertEqual(exp_by_rva[rva]["status"], "MISSING", exp_by_rva[rva])
                self.assertNotIn(stray, {r.get("symbol") for r in res["expected"] + res["rows"]})

    def test_issue_2193_writing_a_parent_does_not_rotate_the_stray_handler(self):
        # Writing P gives P's handler row to P's own handler. The inline's handler must not move on to Q's row and
        # surface there as a new emitted-row failure (GiantBirdAIUpdate.cpp: onEnter, then lookForInnerTarget).
        fx = self._issue_2193_fixture()
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                base_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"], rows=fx["rows"],
                                             pe_bytes=fx["pe"], obj_bytes=fx["base_obj"], source_text=fx["source"])
                head_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"], rows=fx["rows"],
                                             pe_bytes=fx["pe"], obj_bytes=fx["head_obj"], source_text=fx["source"])
                exp_by_rva = {int(r["rva"], 16): r for r in head_res["expected"]}
                self.assertEqual(exp_by_rva[fx["rva_hp"]]["status"], "MATCH")
                self.assertEqual(exp_by_rva[fx["rva_hp"]]["symbol"], "__ehhandler$" + fx["p_name"])
                self.assertEqual(exp_by_rva[fx["rva_hq"]]["status"], "MISSING", exp_by_rva[fx["rva_hq"]])
                _, rules, hints = compare.reduction(compare.index({fx["tu"]: base_res}),
                                                    compare.index({fx["tu"]: head_res}))
                self.assertNotIn("emitted-row", rules, hints)

    def test_issue_2193_comdat_handler_does_not_steal_placeholder_owned_handler(self):
        # Even when an unwritten owned parent still carries a placeholder name (GiantBirdAIUpdate 0x0077E50C
        # lookForInnerTarget@Rva00369FDFGuardMachine), a select-any COMDAT handler from another object must not
        # take its handler row and fail with WRONG_RELOCATION or rotate onto the next free row.
        fx = self._issue_2193_fixture()
        rows = copy.deepcopy(fx["rows"])
        ph_parent = "?lookForInnerTarget@Rva00001280Guard@@QAE_NXZ"
        for r in rows:
            if int(r["rva"], 16) == 0x1280:
                r["name"] = ph_parent
                r["accepted_names"] = [ph_parent]
            elif int(r["rva"], 16) == fx["rva_hq"]:
                r["name"] = "__ehhandler$" + ph_parent
                r["accepted_names"] = ["__ehhandler$" + ph_parent]
        source = fx["source"].replace("??0Issue2193Buffer@@QAE@H@Z", ph_parent)
        for variant, judge in self.judges.items():
            with self.subTest(variant=variant):
                base_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"], rows=rows,
                                             pe_bytes=fx["pe"], obj_bytes=fx["base_obj"], source_text=source)
                head_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"], rows=rows,
                                             pe_bytes=fx["pe"], obj_bytes=fx["head_obj"], source_text=source)
                exp_by_rva = {int(r["rva"], 16): r for r in head_res["expected"]}
                self.assertEqual(exp_by_rva[fx["rva_hp"]]["status"], "MATCH")
                self.assertEqual(exp_by_rva[fx["rva_hq"]]["status"], "MISSING", exp_by_rva[fx["rva_hq"]])
                _, rules, hints = compare.reduction(compare.index({fx["tu"]: base_res}),
                                                    compare.index({fx["tu"]: head_res}))
                self.assertNotIn("emitted-row", rules, hints)


if __name__ == "__main__":
    unittest.main()
