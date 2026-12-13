"""Small synthetic PE and ledger. No retail inputs, compiler or judge."""
import hashlib
from pathlib import Path
import sqlite3
import struct
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reference_index as refs


def fixture():
    data = bytearray(0x600)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 60, 0x80)
    struct.pack_into("<4sHH", data, 0x80, b"PE\0\0", 0x14c, 2)
    struct.pack_into("<H", data, 0x94, 224)
    struct.pack_into("<H", data, 0x98, 0x10b)
    struct.pack_into("<I", data, 0xb4, 0x400000)
    for off, rva, raw, flags in [(0x178, 0x1000, 0x200, 0x60000020),
                                  (0x1a0, 0x2000, 0x400, 0x40000040)]:
        struct.pack_into("<4I", data, off + 8, 512, rva, 512, raw)
        struct.pack_into("<I", data, off + 36, flags)
    # MOV containing E8, indirect CALL, direct CALL, interior target, RET.
    data[0x200:0x212] = bytes.fromhex("b8 e8000000 ffd0 e8 14000000 e8 10000000 c3")
    data[0x220:0x222] = b"\x90\xc3"
    data[0x230:0x236] = bytes.fromhex("e8 ebffffff 0f")  # truncated final instruction
    struct.pack_into("<III", data, 0x400, 0x401020, 0x401021, 0x401020)
    return bytes(data)


class ReferenceTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("BEGIN")
        data = fixture()
        self.pin = hashlib.sha256(data).hexdigest()
        self.blob = Mock(return_value=("tree", "oid", data))
        rows = [dict(rva=hex(rva), role="owned", size=size, object="unit", name=hex(rva))
                for rva, size in [(0x1000, 18), (0x1020, 2), (0x1030, 6), (0x1040, 5)]]
        rows.append(dict(rva="0x1041", role="jumptable", size=4))
        self.ledger = dict(snapshot="a" * 64, rows=rows, objects=[dict(object_id="unit", tu="src/a.cpp")])
        self.symbols = dict(retail_sha256=self.pin, map_snapshot=self.ledger["snapshot"], vtables={
            "A": [dict(rva="0x2000", slots="3", slot_rvas="0x1000", confidence="low",
                       evidence="?:deleting-dtor at slot 0 (an unreferenced table may abut)")],
            "B": [dict(rva="0x2000", slots="1", slot_rvas="0x1020", binding_evidence={"why": "test"})],
        })

    def build(self, *backends):
        with (patch.object(refs, "RETAIL_SHA256", self.pin),
              patch.object(refs, "_retail_blob", self.blob),
              patch.object(refs, "_decoders", return_value=iter(backends))):
            return refs.build(self.db, Path("."), "revision", ledger=self.ledger, symbols=self.symbols)

    def test_identity_checks_precede_parsing(self):
        self.blob.return_value = ("tree", "oid", b"wrong")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.build()
        self.symbols["map_snapshot"] = self.symbols["retail_sha256"]
        with self.assertRaisesRegex(ValueError, "snapshot"):
            self.build()
        self.blob.assert_called_once_with(Path("."), "revision")

    def test_full_slots_without_decoder_and_caller_rollback(self):
        stats = self.build()
        self.assertEqual(stats["decoder"], "unavailable")
        self.assertEqual((stats["overlapping_rows"], stats["unmapped_slots"]), (1, 1))
        result = refs.lookup(self.db, 0x1020)
        self.assertEqual(result["coverage"], stats)
        first, last = result["vtable_slots"]
        self.assertTrue(first["ambiguous"])
        self.assertEqual([b["slot_agrees"] for b in first["bindings"]], [False, True])
        self.assertEqual(first["bindings"][1]["binding_evidence"], {"why": "test"})
        self.assertEqual((last["slot"], last["slot_rva"]), (2, 0x2008))
        binding, = last["bindings"]
        self.assertTrue(binding["open_extent"])
        self.assertIsNone(binding["slot_agrees"])
        self.assertTrue(refs.lookup(self.db, 0x1020, 1)["truncated"]["vtable_slots"])
        self.assertEqual(refs.lookup(self.db, 0x1020, coverage=stats), result)
        keys = {r[0] for r in self.db.execute("SELECT word FROM ref_vtable_key WHERE vtable_rva=?", (0x2000,))}
        self.assertEqual(keys, {"a", "b"})
        self.db.rollback()
        self.assertIsNone(self.db.execute("SELECT name FROM sqlite_master WHERE name='ref_meta'").fetchone())
        self.assertIsNone(self.db.execute("SELECT name FROM sqlite_master WHERE name='ref_vtable_key'").fetchone())

    def test_vtable_keys_extract_qualified_names_and_templates(self):
        self.assertEqual(refs._vtable_keys("??_7Measure@Demo@@6B@"),
                         {"??_7measure@demo@@6b@", "demo::measure", "measure"})
        self.assertEqual(refs._vtable_keys("??_7?$DynamicVectorClass@PAVRenderObjClass@@@@6B@"),
                         {"??_7?$dynamicvectorclass@pavrenderobjclass@@@@6b@", "dynamicvectorclass"})
        self.assertEqual(refs._vtable_keys("Demo::Map<int, Vec<int> >::`vftable'{for `Base'}"),
                         {"demo::map<int, vec<int> >::`vftable'{for `base'}", "demo::map", "map"})

    def test_overlapping_tables(self):
        del self.symbols["vtables"]["A"][0]["evidence"]
        self.symbols["vtables"]["C"] = [dict(rva="0x2008", slots="1", slot_rvas="0x1020")]
        self.build()
        _, tail, other = refs.lookup(self.db, 0x1020)["vtable_slots"]
        self.assertEqual(tail["bindings"][0]["overlap_rva"], other["vtable_rva"])
        self.assertTrue(tail["bindings"][0]["open_extent"])
        self.assertFalse(other["bindings"][0]["open_extent"])

    def test_installed_decoders(self):
        backends = list(refs._decoders())
        if not backends:
            self.skipTest("no optional x86 decoder installed")
        for backend in backends:
            with self.subTest(decoder=backend[0]):
                stats = self.build(backend)
                self.assertEqual((stats["direct_calls"], stats["indirect_calls"], stats["unmapped_calls"]), (1, 1, 1))
                self.assertEqual((stats["partial_rows"], stats["discarded_calls"]), (1, 1))
                caller, = refs.lookup(self.db, 0x1020)["callers"]
                self.assertEqual((caller["rva"], caller["site_rva"], caller["tu"]), (0x1000, 0x1007, "src/a.cpp"))
                callee, = refs.lookup(self.db, 0x1000)["callees"]
                self.assertEqual(callee["rva"], 0x1020)

    def test_capstone_fast_matches_detail_decoder(self):
        try:
            import capstone
        except (ImportError, OSError):
            self.skipTest("capstone not installed")
        fast = dict(refs._decoders()).get("capstone")
        with patch.object(capstone, "_cs_insn", None):
            detail = dict(refs._decoders()).get("capstone")
        self.assertIsNotNone(fast)
        self.assertIsNotNone(detail)
        cases = [
            ("empty", b""),
            ("no_call_bytes", bytes.fromhex("55 8b ec 33 c0 5d c3")),
            ("near32_pos_neg", bytes.fromhex("e8 14000000 e8 f0ffffff c3")),
            ("prefixed_near", bytes.fromhex("66 e8 1400 67 e8 14000000 2e e8 14000000 f3 e8 14000000 c3")),
            ("indirect_plain_prefixed", bytes.fromhex("ff d0 ff 15 00104000 64 ff 15 10000000 66 ff d0 c3")),
            ("far_and_lcall", bytes.fromhex("ff 18 66 ff 18 9a 78563412 3300 66 9a 3412 3300 c3")),
            ("partial_truncated", bytes.fromhex("e8 14000000 0f")),
            ("bytearray_input", bytearray.fromhex("e8 14000000 ff d0 c3")),
            ("memoryview_input", memoryview(bytes.fromhex("e8 14000000 c3"))),
        ]
        for name, buf in cases:
            with self.subTest(case=name):
                self.assertEqual(fast(buf, 0x401000), detail(buf, 0x401000))
        self.assertEqual(fast(bytes.fromhex("66 e8 1400 67 e8 14000000 c3"), 0x401000),
                         (11, [(0x401004, 0x40101e)], 0, 1))

    def test_single_binding_mismatched_and_unlisted_slots(self):
        self.symbols["vtables"] = {
            "Solo": [dict(rva="0x2000", slots="3", slot_rvas="0x1000|0x1020")]
        }
        stats = self.build()
        self.assertEqual((stats["vtables"], stats["unlisted_slots"], stats["mismatched_slots"],
                          stats["unmapped_slots"], stats["vtable_slots"]), (1, 1, 2, 1, 2))
        first, last = refs.lookup(self.db, 0x1020)["vtable_slots"]
        self.assertTrue(first["ambiguous"])
        self.assertIs(first["bindings"][0]["slot_agrees"], False)
        self.assertFalse(last["ambiguous"])
        self.assertIsNone(last["bindings"][0]["slot_agrees"])


if __name__ == "__main__":
    unittest.main()
