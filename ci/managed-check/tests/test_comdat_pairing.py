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
TOOLS_JUDGE = REPO_ROOT / "tools" / "judge"
TOOLS_REF = TOOLS_JUDGE / "runner-tools"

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
        - symbols: optional list of (name, value) or (name, value, storage, type) in place of `symbol`, in this order
        - data: bytes
        - selection: COMDAT selection (0=non-COMDAT, 1=NODUPLICATES, 2=ANY, 5=ASSOCIATIVE)
        - assoc_section: 1-based section index when selection == 5
        - storage: COFF storage class (default 2=EXTERNAL; use 3=STATIC for $L)
        - symbol_type: COFF symbol type (default 0x20=function; use 0 for data such as $T)
        - characteristics: section flags without the COMDAT bit (default 0x60000020=code)
        - relocs: list of (offset, reloc_type, target) where target is a symbol name, or (name, section_index) for a
          symbol whose name repeats in several sections (object-local statics such as $S1)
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
        for entry in spec.get("symbols", [(spec.get("symbol"), 0)]):
            # (name, value) uses the section's storage/type; (name, value, storage, type) sets them per symbol.
            sym_name, value = entry[0], entry[1]
            sym_storage = entry[2] if len(entry) > 2 else spec.get("storage", 2)   # EXTERNAL (2) or STATIC (3)
            sym_type = entry[3] if len(entry) > 3 else spec.get("symbol_type", 0x20)  # function unless set otherwise
            sym_index[sym_name] = len(sym_records)
            sym_index[(sym_name, idx)] = len(sym_records)
            sym_records.append(struct.pack(
                "<8sIhHBB",
                encode_name(sym_name),
                value,
                idx,
                sym_type,
                sym_storage,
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
            runner_tools.symlink_to(TOOLS_REF)
        except OSError:
            pass

    code_root = TOOLS_JUDGE
    ref_root = TOOLS_REF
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
        cls.judges = {"tools": load_judge_module(cls.tmp, "tools")}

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
        judge = self.judges["tools"]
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

    # hcanim.cpp: two functions of one unit with identical bodies, folded by /OPT:ICF into one retail copy.
    ICF_A = "?add_channel@Fixture@@AAEXPAVTimeCoded@@@Z"
    ICF_B = "?add_channel@Fixture@@AAEXPAVAdaptive@@@Z"
    ICF_HELPER = "?Helper@@YAXXZ"

    def _icf_sibling_fixture(self, *, listed, fold_object=None):
        tu = "src/Code/Libraries/Source/WWVegas/WW3D2/hcanim_fixture.cpp"
        oid, helper_oid = "O00005000", "O00005200"
        rva_caller, rva_fold, rva_helper = 0x00005000, 0x00005100, 0x00005200
        call = lambda at, to: b"\xe8" + struct.pack("<I", (to - (at + 5)) & 0xFFFFFFFF)
        caller_retail = call(rva_caller, rva_fold) + call(rva_caller + 5, rva_fold) + b"\xc3"
        fold_retail = bytes.fromhex("8b44240450") + call(rva_fold + 5, rva_helper) + bytes.fromhex("59c20400")
        pe = make_pe_layout(rva_caller, [(rva_caller, caller_retail), (rva_fold, fold_retail), (rva_helper, b"\xc3")])
        rows = [
            make_row(rva_caller, len(caller_retail), "owned", "?Load@Fixture@@QAEXXZ", oid),
            make_row(rva_fold, len(fold_retail), "icf_fold", self.ICF_A, fold_object or oid,
                     accepted=sorted(listed), fold_group="F%08X" % rva_fold),
            make_row(rva_helper, 1, "owned", self.ICF_HELPER, helper_oid),
        ]
        objects = [
            {"object_id": oid, "tu": tu, "text_ranges": "0x%08X-0x%08X" % (rva_caller, rva_fold + len(fold_retail))},
            {"object_id": helper_oid, "tu": "src/unk/%s.cpp" % helper_oid,
             "text_ranges": "0x%08X-0x%08X" % (rva_helper, rva_helper + 1)},
        ]
        if fold_object:
            objects.append({"object_id": fold_object, "tu": "src/unk/%s.cpp" % fold_object,
                            "text_ranges": "0x%08X-0x%08X" % (rva_fold, rva_fold + len(fold_retail))})
        source = f"// FUNCTION: BFME2 0x{rva_caller:08X} size={len(caller_retail)}\n"
        return {"tu": tu, "oid": oid, "pe": pe, "rows": rows, "objects": objects, "source": source,
                "rva_caller": rva_caller, "rva_fold": rva_fold}

    def _icf_sibling_object(self, *, b_target=None, b_calls=True, b_assoc=None):
        body = bytes.fromhex("8b44240450e80000000059c20400")
        sections = [
            {"symbol": "?Load@Fixture@@QAEXXZ", "data": bytes.fromhex("e800000000e800000000c3"), "selection": 1,
             "relocs": [(1, 20, self.ICF_A), (6, 20, self.ICF_B if b_calls else self.ICF_A)]},
            {"symbol": self.ICF_A, "data": body, "selection": 1, "relocs": [(6, 20, self.ICF_HELPER)]},
            {"symbol": self.ICF_B, "data": body, "selection": 1, "relocs": [(6, 20, b_target or self.ICF_HELPER)]},
        ]
        if b_assoc:
            sections.append({"name": b_assoc, "symbols": [], "data": b"\x00" * 8, "selection": 5, "assoc_section": 3,
                             "characteristics": 0x40300040})
        externs = [self.ICF_HELPER] + ([b_target] if b_target else [])
        return build_coff_obj(sections, externs=externs)

    def _run_icf_sibling(self, fx, head_obj):
        out = {}
        for variant, judge in self.judges.items():
            base_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"], rows=fx["rows"],
                                         pe_bytes=fx["pe"], obj_bytes=build_coff_obj([]),
                                         source_text=fx["source"], objects=fx["objects"])
            head_res, _ = run_judge_case(judge, self.tmp, tu=fx["tu"], object_id=fx["oid"], rows=fx["rows"],
                                         pe_bytes=fx["pe"], obj_bytes=head_obj,
                                         source_text=fx["source"], objects=fx["objects"])
            _, rules, _ = compare.reduction(compare.index({fx["tu"]: base_res}), compare.index({fx["tu"]: head_res}))
            out[variant] = (head_res, rules)
        return out

    def test_icf_sibling_same_unit_listed_fold_accepted(self):
        fx = self._icf_sibling_fixture(listed=[self.ICF_A, self.ICF_B])
        for variant, (res, rules) in self._run_icf_sibling(fx, self._icf_sibling_object()).items():
            with self.subTest(variant=variant):
                row = {int(r["rva"], 16): r for r in res["rows"]}[fx["rva_caller"]]
                self.assertEqual((row["status"], row["proof"]), ("MATCH", "proven"))
                fold = {int(r["rva"], 16): r for r in res["expected"]}[fx["rva_fold"]]
                self.assertEqual(fold["status"], "MATCH")
                self.assertEqual(res["rejected_extras"], [])
                extra, = [e for e in res["accepted_extras"] if e["symbol"] in (self.ICF_A, self.ICF_B)]
                self.assertEqual(extra["classification"], "extra_icf_sibling")
                self.assertEqual(extra["icf_sibling_of"], fold["symbol"])
                self.assertNotEqual(extra["symbol"], fold["symbol"])
                self.assertFalse(extra["credited"])
                self.assertEqual(extra["relocation_check"]["status"], "MATCH")
                self.assertNotIn("unexpected-code", rules)

    def test_icf_sibling_unlisted_name_still_rejected(self):
        # The map names only one member of the fold: the other name stays unproven and its definition is refused.
        fx = self._icf_sibling_fixture(listed=[self.ICF_A])
        for variant, (res, rules) in self._run_icf_sibling(fx, self._icf_sibling_object()).items():
            with self.subTest(variant=variant):
                self.assertEqual([e["symbol"] for e in res["rejected_extras"]], [self.ICF_B])
                row = {int(r["rva"], 16): r for r in res["rows"]}[fx["rva_caller"]]
                self.assertIn("fold name absent from map", row["relocation_check"]["why"])
                self.assertIn("unexpected-code", rules)

    def test_icf_sibling_different_relocation_target_rejected(self):
        # Equal bytes but a different callee: not what /OPT:ICF folds, whatever the names say.
        fx = self._icf_sibling_fixture(listed=[self.ICF_A, self.ICF_B])
        head_obj = self._icf_sibling_object(b_target="?Other@@YAXXZ")
        for variant, (res, rules) in self._run_icf_sibling(fx, head_obj).items():
            with self.subTest(variant=variant):
                self.assertIn(self.ICF_B, [e["symbol"] for e in res["rejected_extras"]])
                self.assertNotIn("extra_icf_sibling", [e["classification"] for e in res["accepted_extras"]])
                self.assertIn("unexpected-code", rules)

    def test_icf_sibling_with_eh_associative_section_rejected(self):
        fx = self._icf_sibling_fixture(listed=[self.ICF_A, self.ICF_B])
        head_obj = self._icf_sibling_object(b_assoc=".xdata$x")
        for variant, (res, rules) in self._run_icf_sibling(fx, head_obj).items():
            with self.subTest(variant=variant):
                self.assertNotIn("extra_icf_sibling", [e["classification"] for e in res["accepted_extras"]])
                self.assertIn("unexpected-code", rules)

    def test_icf_sibling_without_retail_binding_rejected(self):
        # Nothing this unit keeps calls the second member: no retail operand shows where it went.
        fx = self._icf_sibling_fixture(listed=[self.ICF_A, self.ICF_B])
        head_obj = self._icf_sibling_object(b_calls=False)
        for variant, (res, rules) in self._run_icf_sibling(fx, head_obj).items():
            with self.subTest(variant=variant):
                self.assertNotIn("extra_icf_sibling", [e["classification"] for e in res["accepted_extras"]])
                self.assertTrue(res["rejected_extras"])
                self.assertIn("unexpected-code", rules)

    def test_icf_sibling_fold_row_of_another_object_rejected(self):
        # A fold kept in another object is icf_member's case; overloads of one member never pass its respelling guard.
        fx = self._icf_sibling_fixture(listed=[self.ICF_A, self.ICF_B], fold_object="O00005800")
        for variant, (res, rules) in self._run_icf_sibling(fx, self._icf_sibling_object()).items():
            with self.subTest(variant=variant):
                self.assertNotIn("extra_icf_sibling", [e["classification"] for e in res["accepted_extras"]])
                self.assertNotIn("extra_icf_member", [e["classification"] for e in res["accepted_extras"]])
                self.assertIn("unexpected-code", rules)

    def test_icf_identical_compares_labels_by_offset_and_others_by_name(self):
        judge = self.judges["tools"]
        policy = judge.classify_extras.__globals__
        body = bytes.fromhex("ff2485") + b"\x00" * 4 + bytes.fromhex("c3c3") + b"\x00" * 8

        def section(name, labels, table, *, target=None):
            syms = [(name, 0, 2, 0x20)] + [(lbl, off, 3, 0) for lbl, off in labels]
            relocs = [(3, 6, table)] + ([(11, 6, labels[0][0])] if target is None else [(11, 6, target)])
            return {"symbols": syms, "data": body, "selection": 1, "relocs": relocs}

        def check(a_spec, b_spec, extra=(), externs=()):
            path = self.tmp / ("icf_%s.obj" % hashlib.sha256(repr((a_spec, b_spec, extra)).encode()).hexdigest()[:10])
            path.write_bytes(build_coff_obj([a_spec, b_spec, *extra], externs=externs))
            obj = judge.coff(path)
            return policy["icf_identical"](obj, obj.index(a_spec["symbols"][0][0]), obj.index(b_spec["symbols"][0][0]))

        a = section("?f@C@@AAEXH@Z", [("$L1", 7), ("$L2", 8)], "$L2")
        same = section("?f@C@@AAEXN@Z", [("$L9", 7), ("$L8", 8)], "$L8")       # other names, same offsets
        moved = section("?f@C@@AAEXN@Z", [("$L9", 8), ("$L8", 7)], "$L8")      # table entry at another offset
        named = section("?f@C@@AAEXN@Z", [("$L9", 7), ("$L8", 8)], "$L8", target="?g@@YAXXZ")
        self.assertTrue(check(a, same))
        self.assertFalse(check(a, moved))
        self.assertFalse(check(a, named, externs=["?g@@YAXXZ"]))
        debug = {"name": ".debug$F", "symbols": [], "data": b"\x00" * 16, "selection": 5, "assoc_section": 2,
                 "characteristics": 0x42100040}
        funclet = {"name": ".text$x", "symbols": [], "data": b"\xc3", "selection": 5, "assoc_section": 2}
        self.assertTrue(check(a, same, extra=[debug]))
        self.assertFalse(check(a, same, extra=[funclet]))

    def _icf_check(self, specs, a, b, externs=()):
        judge = self.judges["tools"]
        policy = judge.classify_extras.__globals__
        path = self.tmp / ("icf2_%s.obj" % hashlib.sha256(repr((specs, a, b)).encode()).hexdigest()[:12])
        path.write_bytes(build_coff_obj(specs, externs=externs))
        obj = judge.coff(path)
        return policy["icf_identical"](obj, obj.index(a), obj.index(b))

    def test_astra_icf_identical_distinct_static_targets_refused(self):
        # Astra: two object-local statics both named $S1, in sections 3 and 4 with different contents, are different
        # relocation targets; equal names must not make the two functions ICF-identical.
        load = bytes.fromhex("a100000000c3")   # mov eax, [$S1]; ret
        fa, fb = "?f@C@@AAEXH@Z", "?f@C@@AAEXN@Z"

        def specs(b_target_section):
            return [
                {"symbol": fa, "data": load, "selection": 1, "relocs": [(1, 6, ("$S1", 3))]},
                {"symbol": fb, "data": load, "selection": 1, "relocs": [(1, 6, ("$S1", b_target_section))]},
                {"name": ".rdata", "symbol": "$S1", "data": bytes.fromhex("01010101"), "storage": 3,
                 "symbol_type": 0, "characteristics": 0x40300040},
                {"name": ".rdata", "symbol": "$S1", "data": bytes.fromhex("02020202"), "storage": 3,
                 "symbol_type": 0, "characteristics": 0x40300040},
            ]
        self.assertFalse(self._icf_check(specs(4), fa, fb))
        self.assertTrue(self._icf_check(specs(3), fa, fb))     # the exact same section and offset

    def test_astra_icf_identical_weak_target_and_section_name_refused(self):
        # P1 #1: weak external relocation targets (storage class 105) must fail closed even when section/value match.
        body = bytes.fromhex("e800000000c3")
        fa, fb = "?f@C@@AAEXH@Z", "?f@C@@AAEXN@Z"
        weak_specs = [
            {"symbol": fa, "data": body, "selection": 1, "relocs": [(1, 20, "?w1@@YAXXZ")]},
            {"symbol": fb, "data": body, "selection": 1, "relocs": [(1, 20, "?w2@@YAXXZ")]},
        ]
        # Construct COFF directly with storage=105 weak externals:
        judge = self.judges["tools"]
        policy = judge.classify_extras.__globals__
        raw_weak = bytearray(build_coff_obj(weak_specs, externs=["?w1@@YAXXZ", "?w2@@YAXXZ"]))
        # Patch undefined external symbol storage classes (2 -> 105) for ?w1 and ?w2
        obj0 = judge.coff(self._write_tmp("icf_weak_probe.obj", bytes(raw_weak)))
        sym_off = struct.unpack_from("<I", raw_weak, 8)[0]
        for idx, s in enumerate(obj0.symbols):
            if s.get("name") in ("?w1@@YAXXZ", "?w2@@YAXXZ"):
                raw_weak[sym_off + idx * 18 + 16] = 105
        obj_weak = judge.coff(self._write_tmp("icf_weak_105.obj", bytes(raw_weak)))
        self.assertFalse(policy["icf_identical"](obj_weak, obj_weak.index(fa), obj_weak.index(fb)))
        # P1 #2: differing output section names (.text vs .init) must be refused even with identical bytes/flags.
        sec_specs = [
            {"name": ".text", "symbol": fa, "data": bytes.fromhex("33c0c3"), "selection": 1},
            {"name": ".init", "symbol": fb, "data": bytes.fromhex("33c0c3"), "selection": 1},
        ]
        self.assertFalse(self._icf_check(sec_specs, fa, fb))

    def _write_tmp(self, name, data):
        p = self.tmp / name
        p.write_bytes(data)
        return p

    def test_astra_icf_identical_associative_tree_refused(self):
        body = bytes.fromhex("33c0c3")
        fa, fb = "?f@C@@AAEXH@Z", "?f@C@@AAEXN@Z"

        def specs(*assoc):
            out = [{"symbol": fa, "data": body, "selection": 1}, {"symbol": fb, "data": body, "selection": 1}]
            for name, parent, chars in assoc:
                out.append({"name": name, "symbols": [], "data": bytes(8), "selection": 5,
                            "assoc_section": parent, "characteristics": chars})
            return out
        discard, plain = 0x42100040, 0x40300040
        self.assertTrue(self._icf_check(specs(), fa, fb))
        self.assertTrue(self._icf_check(specs((".debug$S", 2, discard)), fa, fb))
        self.assertTrue(self._icf_check(specs((".debug$S", 2, plain | 0x800)), fa, fb))   # IMAGE_SCN_LNK_REMOVE
        # A name that merely starts with .debug, without the discardable/remove flag: refused.
        self.assertFalse(self._icf_check(specs((".debugX", 2, plain)), fa, fb))
        self.assertFalse(self._icf_check(specs((".debugX", 2, discard)), fa, fb))
        self.assertFalse(self._icf_check(specs((".debug$S", 2, plain)), fa, fb))
        # Transitive: a discardable .debug$F whose own associative child is an EH funclet or a non-debug section.
        self.assertFalse(self._icf_check(specs((".debug$F", 2, discard), (".text$x", 3, 0x60000020)), fa, fb))
        self.assertFalse(self._icf_check(specs((".debug$F", 2, discard), (".debugX", 3, plain)), fa, fb))
        self.assertTrue(self._icf_check(specs((".debug$F", 2, discard), (".debug$S", 3, discard)), fa, fb))

    def test_icf_sibling_requires_finalized_proven_pair_and_hard_bindings(self):
        judge = self.judges["tools"]
        policy = judge.classify_extras.__globals__
        fx = self._icf_sibling_fixture(listed=[self.ICF_A, self.ICF_B])
        path = self.tmp / "icf_sibling_direct.obj"
        path.write_bytes(self._icf_sibling_object())
        obj = judge.coff(path)
        ia, ib = obj.index(self.ICF_A), obj.index(self.ICF_B)
        target = fx["rva_fold"]
        rows = {int(r["rva"], 16): r for r in fx["rows"]}
        sym = obj.symbols[ib]
        root = obj.root(sym["section"])

        def run(**over):
            checker = types.SimpleNamespace(rows=rows, unit=fx["objects"][0], object_of=lambda row: row["object"],
                                            paired={target: self.ICF_A}, proven_paired={target: self.ICF_A},
                                            bindings={ia: target, ib: target}, soft=set(),
                                            verify=lambda index, rva: {"status": "MATCH", "proofs": []})
            for key, value in over.items():
                if value is None:
                    delattr(checker, key)
                else:
                    setattr(checker, key, value)
            return policy["icf_sibling"](checker, obj, ib, self.ICF_B, sym, root, obj.comdat.get(root, 0), {target})

        self.assertEqual(run(), (target, {"status": "MATCH", "proofs": []}))
        self.assertIsNone(run(proven_paired=None))                 # no finalized verdict
        self.assertIsNone(run(proven_paired={}))                   # byte pairing only, its walk did not end MATCH
        self.assertIsNone(run(paired={}, proven_paired={target: self.ICF_A}))
        self.assertIsNone(run(soft={ib}))                          # this symbol only soft-bound
        self.assertIsNone(run(soft={ia}))                          # the sibling only soft-bound
        self.assertIsNone(run(soft=None))
        self.assertIsNone(run(bindings={ib: target}))              # sibling not bound to the fold
        self.assertIsNone(run(bindings={ia: target}))              # this symbol not bound by a proven walk

        def rebinding_verify(bindings, index):
            # A walk that drops one binding: whatever verify() reports, the fold no longer holds both symbols.
            def verify(i, rva):
                bindings.pop(index)
                return {"status": "MATCH", "proofs": []}
            return verify
        for dropped in (ia, ib):
            with self.subTest(dropped=dropped):
                bindings = {ia: target, ib: target}
                self.assertIsNone(run(bindings=bindings, verify=rebinding_verify(bindings, dropped)))
    def test_checker_pin_matches_verdict_digest(self):
        """PIN['checker'] must equal checker_identity.verdict_digest(tools/judge), not checker_digest."""
        repo = Path(__file__).resolve().parents[3]
        sys.path.insert(0, str(repo / "ci" / "managed-check"))
        sys.path.insert(0, str(repo / "tools" / "judge"))
        import common as mc_common
        import checker_identity
        expected = checker_identity.verdict_digest(repo / "tools" / "judge")
        self.assertEqual(mc_common.PIN["checker"], expected)

    def test_cached_config_read_accepts_payload_kwarg(self):
        """compare._install_config_and_ledger_memos must match judge._config_read(path, payload=...) and judge.ledger(job, verified_blobs=...)."""
        repo = Path(__file__).resolve().parents[3]
        sys.path.insert(0, str(repo / "ci" / "managed-check"))
        import compare as mc_compare
        called = {}
        fake_judge = types.SimpleNamespace(
            json=json,
            _CONFIG_LOCK=None,
            _config_read=lambda path, payload=None: (json.loads(payload), b"orig"),
            ledger=lambda job, verified_blobs=None: called.__setitem__("verified_blobs", verified_blobs) or {"ok": True},
        )
        mc_compare._install_config_and_ledger_memos(fake_judge)
        doc, sig = fake_judge._config_read(Path("nonexistent.json"), payload=b'{"rows": []}')
        self.assertEqual(doc, {"rows": []})
        self.assertEqual(len(sig), 32)
        res = fake_judge.ledger(Path("nonexistent-job"), verified_blobs={"config/map.json": (1, "abc")})
        self.assertEqual(res, {"ok": True})
        self.assertEqual(called["verified_blobs"], {"config/map.json": (1, "abc")})


def similarity_fixture(seed, n_rows=24, n_symbols=40):
    """A TU where nothing pairs exactly or by name: owned and comdat rows with real, family-sharing and placeholder
    names, own-body and select-any symbols (live and dead, some named by another object's rows), all derived from
    the rows' bytes so many pairs clear the 30% similarity floor."""
    import random
    rnd = random.Random(seed)
    oid, tu = "O00002000", f"src/Test/Similarity{seed}.cpp"
    classes = ["Foo", "Bar", "Baz"]
    rows, chunks, retail = [], [], []
    for i in range(n_rows):
        rva = 0x2000 + i * 0x80
        size = rnd.randint(12, 64)
        data = bytes(rnd.choice(b"\x8b\x55\x89\xe5\x50\xc3\x33\xc0\x6a\x00\xe8\x90") for _ in range(size))
        cls = rnd.choice(classes)
        kind = rnd.random()
        if kind < 0.25:
            name = f"?rva{rva:08X}@{cls}@@QAEXXZ"                                  # placeholder name
        elif kind < 0.6:
            name = f"?m{i % 5}@{cls}@@QAEHXZ"                                       # shares a member family
        else:
            name = f"?ledger{i}@{cls}@@QAEXXZ"
        role = "comdat" if rnd.random() < 0.3 else "owned"
        rows.append(make_row(rva, size, role, name, oid))
        chunks.append((rva, data))
        retail.append(data)
    def mutate(data):
        out = bytearray(data)
        for _ in range(rnd.randint(0, max(1, len(out) // 3))):
            out[rnd.randrange(len(out))] = rnd.randrange(256)
        if rnd.random() < 0.3:
            out += bytes(rnd.randrange(256) for _ in range(rnd.randint(1, 12)))
        return bytes(out)
    specs, own_names = [], []
    for j in range(n_symbols):
        cls = rnd.choice(classes)
        kind = rnd.random()
        name = (f"?m{j % 5}@{cls}@@QBEHXZ" if kind < 0.4 else
                f"?ledger{rnd.randrange(n_rows)}@{cls}@@QAEXXZ" if kind < 0.5 else f"?sym{j}@{cls}@@QAEXXZ")
        if any(s["symbol"] == name for s in specs):
            name = f"?dup{j}@{cls}@@QAEXXZ"
        select_any = rnd.random() < 0.45
        specs.append({"symbol": name, "data": mutate(rnd.choice(retail)), "selection": 2 if select_any else 1})
        if not select_any:
            own_names.append(name)
    # Own bodies call some select-any symbols (live); the rest stay unreferenced (dead).
    selectable = [s["symbol"] for s in specs if s["selection"] == 2]
    for spec in specs:
        if spec["selection"] == 1 and selectable and len(spec["data"]) >= 9 and rnd.random() < 0.6:
            spec["relocs"] = [(1, 20, rnd.choice(selectable))]
    # Another object's rows name some selectable symbols (known elsewhere).
    other = [make_row(0x9000 + k * 0x40, 8, "comdat", name, "O00009000")
             for k, name in enumerate(rnd.sample(selectable, min(3, len(selectable))))]
    objects = [{"object_id": oid, "tu": tu}, {"object_id": "O00009000", "tu": "src/Test/Elsewhere.cpp"}]
    source = "".join(f"// FUNCTION: BFME2 {r['rva']}\n" for r in rows)
    return oid, tu, rows + other, objects, make_pe_layout(0x2000, chunks), build_coff_obj(specs), source


class SimilarityPrefilterTests(unittest.TestCase):
    """The fast similarity pass (judge.FAST_SIMILARITY) scores only pairs similarity_candidate can still accept and
    computes a ratio only for a pair the greedy order reaches with both sides free. Its verdicts, pairings and PARTIAL
    scores must equal those of the original pass, which scores every role-compatible pair and sorts them."""
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory(prefix="bfme-prefilter-test-")
        cls.tmp = Path(cls._tmp.name)
        cls.judge = load_judge_module(cls.tmp, "tools")

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def judged(self, fixture, prefilter):
        judge = self.judge
        oid, tu, rows, objects, pe, obj, source = fixture
        ratios = []
        real = judge.difflib.SequenceMatcher
        class Counting(real):
            def ratio(self):
                ratios.append(1)
                return super().ratio()
        saved = judge.FAST_SIMILARITY
        judge.FAST_SIMILARITY = prefilter
        judge.difflib.SequenceMatcher = Counting
        try:
            result, _ = run_judge_case(judge, self.tmp / ("on" if prefilter else "off"), tu=tu, object_id=oid,
                                       rows=rows, pe_bytes=pe, obj_bytes=obj, source_text=source, objects=objects)
        finally:
            judge.difflib.SequenceMatcher = real
            judge.FAST_SIMILARITY = saved
        result = json.loads(json.dumps(result))
        for key in ("compile_s", "check_s"):
            result.pop(key, None)
        return result, len(ratios)

    def test_fast_similarity_keeps_every_verdict(self):
        saved = 0
        partials = 0
        shapes = [(seed, 24, 40) for seed in range(12)] + [(100 + seed, 48, 90) for seed in range(3)]
        for seed, n_rows, n_symbols in shapes:
            with self.subTest(seed=seed):
                fixture = similarity_fixture(seed, n_rows=n_rows, n_symbols=n_symbols)
                full, full_ratios = self.judged(fixture, False)
                fast, fast_ratios = self.judged(fixture, True)
                self.assertEqual(fast, full)
                self.assertLessEqual(fast_ratios, full_ratios)
                saved += full_ratios - fast_ratios
                partials += sum(r["status"] == "PARTIAL" for r in fast["rows"])
        self.assertGreater(partials, 0, "fixtures must exercise similarity pairing")
        self.assertGreater(saved, 0, "the fast pass must skip ratios the greedy pass never needs")


if __name__ == "__main__":
    unittest.main()
