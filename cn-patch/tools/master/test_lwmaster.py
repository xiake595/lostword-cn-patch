"""Tests for lwmaster.  Synthetic by default; set LW_BASELINE_CACHE to a clean official
files/cache directory to also run the full-table checks.

    python -m unittest cn-patch/tools/master/test_lwmaster.py -v
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lwmaster as lw  # noqa: E402


def table_bytes(rows: dict) -> bytes:
    """Encode {int: [str|int]} with the same minimal headers the game uses."""
    out = bytearray()
    n = len(rows)
    out += bytes([0x80 | n]) if n < 16 else b"\xde" + n.to_bytes(2, "big")
    for rid, cells in rows.items():
        out += bytes([rid]) if rid < 128 else b"\xcd" + rid.to_bytes(2, "big")
        out += bytes([0x90 | len(cells)])
        for c in cells:
            if isinstance(c, str):
                out += lw.encode_str(c)
            elif c is None:
                out += b"\xc0"
            elif isinstance(c, float):
                out += b"\xca" + __import__("struct").pack(">f", c)
            else:
                out += b"\xd2" + c.to_bytes(4, "big", signed=True)  # deliberately non-minimal int
    return bytes(out)


class Crypto(unittest.TestCase):
    def test_constants(self):
        key, iv = lw.derive_key_iv()
        self.assertEqual(key.hex(), lw.KEY_HEX)
        self.assertEqual(iv.hex(), lw.IV_HEX)

    def test_empty_table_vector(self):
        t = lw.load_master(lw.EMPTY_TABLE_VECTOR)
        self.assertEqual(t.to_dict(), {})
        self.assertIsNone(t.rotation)
        self.assertEqual(t.encrypt(), lw.EMPTY_TABLE_VECTOR)

    def test_rotation_roundtrip_and_detection(self):
        rows = {i: [i, f"name {i}" * 20, 7] for i in range(1, 400)}
        pt = table_bytes(rows)
        for letter in (None, "J", "M", "P"):
            blob = lw.encrypt_bytes(pt, letter)
            t = lw.load_master(blob)
            got = lw.rotation_amount(t.rotation, len(blob))
            self.assertEqual(got, lw.rotation_amount(letter, len(blob)), letter)
            self.assertEqual(t.encrypt(), blob)

    def test_rejects_non_master(self):
        with self.assertRaises(lw.MsgpackError):
            lw.load_master(b"EAST" + b"\0" * 12)


class Tokeniser(unittest.TestCase):
    def test_preserves_non_minimal_encoding(self):
        pt = table_bytes({1: [1, "a", 1.5, None]})
        self.assertIn(b"\xd2\x00\x00\x00\x01", pt)
        self.assertEqual(lw.serialize(lw.parse(pt)), pt)

    def test_all_formats(self):
        samples = [
            b"\x00", b"\x7f", b"\xff", b"\xc0", b"\xc2", b"\xc3", b"\xcc\x80", b"\xcd\x01\x00",
            b"\xce\x00\x01\x00\x00", b"\xcf" + b"\x00" * 7 + b"\x01", b"\xd0\x80", b"\xd1\x80\x00",
            b"\xd3" + b"\xff" * 8, b"\xca\x3f\x80\x00\x00", b"\xcb" + b"\x00" * 8,
            b"\xa3abc", b"\xd9\x01x", b"\xda\x00\x01x", b"\xdb\x00\x00\x00\x01x",
            b"\xc4\x01\x00", b"\xd4\x01\x02", b"\xc7\x01\x05\xaa", b"\x91\x01", b"\xdc\x00\x01\x01",
            b"\x81\x01\x02", b"\xde\x00\x01\x01\x02",
        ]
        for s in samples:
            self.assertEqual(lw.serialize(lw.parse(s)), s, s.hex())

    def test_trailing_bytes_rejected(self):
        with self.assertRaises(lw.MsgpackError):
            lw.parse(b"\x01\x02")

    def test_encode_str_boundaries(self):
        for n, head in ((31, 0xBF), (32, 0xD9), (255, 0xD9), (256, 0xDA)):
            self.assertEqual(lw.encode_str("x" * n)[0], head)
        self.assertEqual(lw.encode_str("博丽灵梦"), b"\xac" + "博丽灵梦".encode())


class Patch(unittest.TestCase):
    def setUp(self):
        self.rows = {1001: [1001, "Reimu Hakurei", "Reimu Hakurei", 5, 2.5],
                     1002: [1002, "Marisa Kirisame", "Marisa", 6, 1.0]}
        self.pt = table_bytes(self.rows)

    def test_edit_changes_only_target(self):
        t = lw.load_master(lw.encrypt_bytes(self.pt, "P"))
        rep = lw.apply_edits(t, [(1001, 1, "博丽灵梦", "Reimu Hakurei")])
        self.assertEqual(rep[0]["old"], "Reimu Hakurei")
        t2 = lw.load_master(t.encrypt())
        self.assertEqual(t2.rotation, t.rotation)
        d = t2.to_dict()
        self.assertEqual(d[1001][1], "博丽灵梦")
        self.assertEqual(d[1001][2], "Reimu Hakurei")
        self.assertEqual(d[1002], self.rows[1002][:4] + [1.0])
        # bytes outside the edited string are untouched
        old_raw = lw.encode_str("Reimu Hakurei")
        self.assertEqual(t2.plaintext(), self.pt.replace(old_raw, lw.encode_str("博丽灵梦"), 1))

    def test_guards(self):
        t = lw.load_master(lw.encrypt_bytes(self.pt, None))
        with self.assertRaises(TypeError):
            lw.apply_edits(t, [(1001, 3, "x", None)])  # int cell
        with self.assertRaises(ValueError):
            lw.apply_edits(t, [(1001, 1, "x", "stale source")])
        with self.assertRaises(KeyError):
            lw.apply_edits(t, [(9999, 1, "x", None)])
        with self.assertRaises(IndexError):
            lw.apply_edits(t, [(1001, 99, "x", None)])

    def test_edit_formats(self):
        a = lw.parse_edits([{"row": 1, "col": 2, "value": "x"}])
        b = lw.parse_edits({"edits": {"1": {"2": "x"}}})
        self.assertEqual(a[0][1:3], b[0][1:3])

    def test_cli_patch(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            src = d / "4c6c82a379efc3a6900021cb359ab194"
            src.write_bytes(lw.encrypt_bytes(self.pt, "P"))
            (d / "manifest").write_text(json.dumps({"AssetInfos": [{
                "Name": src.name, "AssetPaths": ["Assets/East/Master/UnitMaster.bytes"]}]}))
            edits = d / "e.json"
            edits.write_text(json.dumps([{"row": 1001, "col": 1, "value": "博丽灵梦"}]))
            out = d / "out" / src.name
            self.assertEqual(lw.main(["patch", str(src), str(edits), "-o", str(out),
                                      "--table", "UnitMaster"]), 0)
            t = lw.load_master(out.read_bytes(), "UnitMaster")
            self.assertEqual(t.rotation, "P")
            self.assertEqual(t.to_dict()[1001][1], "博丽灵梦")


class East(unittest.TestCase):
    def test_involution(self):
        png = lw.PNG_MAGIC + b"\r\n\x1a\n" + bytes(range(256)) * 2
        east = lw.east_encode(png)
        self.assertEqual(east[:4], lw.EAST_MAGIC)
        self.assertEqual(lw.east_decode(east), png)


@unittest.skipUnless(os.environ.get("LW_BASELINE_CACHE"), "set LW_BASELINE_CACHE to run")
class Baseline(unittest.TestCase):
    def test_roundtrip_all_tables(self):
        self.assertEqual(lw.main(["roundtrip", os.environ["LW_BASELINE_CACHE"]]), 0)


if __name__ == "__main__":
    unittest.main()
