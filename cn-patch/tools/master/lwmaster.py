#!/usr/bin/env python3
"""lwmaster: Touhou LostWord master-table (files/cache) decrypt / encrypt / patch tool.

Master tables are AES-128-CBC + PKCS#7 encrypted MessagePack maps ``{row_id: [cells...]}``.
A few tables (UnitMaster, GachaMaster, PriceMaster on GL 1.58.0) are additionally rotated:
the game rotates the file right by ``r = (1 << (letter - 'A')) % (len // 3)`` bytes before
decrypting.  Rotation is detected automatically and remembered for re-encryption.

Key/IV derivation, EAST image transform and the metadata literal layout come from the
original translator's guide ("文件解密指北和工具/解密与还原指南.md", CN 6.6.0 analysis), which
also holds for GL 1.58.0.  Rotation handling was added on 2026-12-10 after the GL check.

Editing never re-serialises the whole table: the MessagePack stream is tokenised with the
original bytes kept, and only edited string cells are re-encoded.  An unedited table therefore
re-encrypts to the original bytes exactly.

Requires: pycryptodome (or cryptography).  Python 3.9+.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

# ---------------------------------------------------------------- constants

SEED = "MasterMsgPack"
SALT = "jR3GTK6vR6gPz2MNA7hPiGEYbG6vBsMAS5jaretmHu4PS78zz3YcijFBM9yJha5HL7wn3DFYd4XaFNLB"
KEY_HEX = "7f0605410d1f7935202a1b543f0c2344"
IV_HEX = "272f3e472e44254a1d31000a32252f20"
# 16-byte ciphertext of an empty map (0x80 + 15 x 0x0f); several tables in every cache.
EMPTY_TABLE_VECTOR = bytes.fromhex("9874f918866c4a13594adc559dc0961e")

# Rotation letters observed on GL 1.58.0; only a hint, detection does not depend on it.
KNOWN_ROTATION = {"UnitMaster": "P", "GachaMaster": "J", "PriceMaster": "M"}

EAST_MAGIC = b"EAST"
PNG_MAGIC = b"\x89PNG"
EAST_CONST = bytes(a ^ b for a, b in zip(EAST_MAGIC, PNG_MAGIC))  # cc 11 1d 13


# ---------------------------------------------------------------- AES backend

def _aes_backend():
    try:
        from Crypto.Cipher import AES  # pycryptodome

        def dec(data, key, iv):
            return AES.new(key, AES.MODE_CBC, iv).decrypt(data)

        def enc(data, key, iv):
            return AES.new(key, AES.MODE_CBC, iv).encrypt(data)

        return dec, enc
    except ImportError:
        pass
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

        def dec(data, key, iv):
            d = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
            return d.update(data) + d.finalize()

        def enc(data, key, iv):
            e = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
            return e.update(data) + e.finalize()

        return dec, enc
    except ImportError:
        sys.exit("lwmaster: need pycryptodome (pip install pycryptodome) or cryptography")


_aes_dec, _aes_enc = _aes_backend()


def derive_key_iv(seed: str = SEED, salt: str = SALT) -> tuple[bytes, bytes]:
    """MasterMsgPack.MakeAES: two 16-round XOR chains sharing one running state."""
    state = len(seed)

    def gen(n):
        nonlocal state
        out = bytearray()
        for i in range(n):
            b = ord(seed[i % len(seed)])
            out.append(ord(salt[state % len(salt)]) ^ b)
            state += b
        return bytes(out)

    key = gen(16)
    iv = gen(16)
    if max(key + iv) >= 0x80:
        # The game UTF-8 encodes the derived string and keeps 16 bytes.
        raise ValueError("derived key/iv contains non-ASCII chars; UTF-8 truncation not implemented")
    return key, iv


KEY, IV = derive_key_iv()


def pkcs7_pad(data: bytes) -> bytes:
    n = 16 - len(data) % 16
    return data + bytes([n]) * n


def pkcs7_unpad(data: bytes) -> bytes:
    if not data or len(data) % 16:
        raise ValueError("bad length for PKCS#7")
    n = data[-1]
    if not 1 <= n <= 16 or data[-n:] != bytes([n]) * n:
        raise ValueError("bad PKCS#7 padding")
    return data[:-n]


def rotation_amount(letter: str | None, length: int) -> int:
    if not letter:
        return 0
    third = length // 3
    if third == 0:
        return 0
    return (1 << (ord(letter) - ord("A"))) % third


def rotate_right(data: bytes, r: int) -> bytes:
    return data[-r:] + data[:-r] if r else data


def rotate_left(data: bytes, r: int) -> bytes:
    return data[r:] + data[:r] if r else data


# ---------------------------------------------------------------- MessagePack tokeniser

class MsgpackError(ValueError):
    pass


@dataclass
class Node:
    """One MessagePack value with its original encoding.

    kind: 'map' | 'array' | 'str' | 'int' | 'float' | 'nil' | 'bool' | 'bin' | 'ext'
    raw:  for containers the header bytes, otherwise the whole encoded value
    items: containers only; maps store keys and values alternately
    new: replacement value for an edited 'str' node (None = unchanged)
    """

    kind: str
    raw: bytes
    value: object = None
    items: list = field(default_factory=list)
    new: str | None = None


def _parse(buf: bytes, pos: int) -> tuple[Node, int]:
    if pos >= len(buf):
        raise MsgpackError(f"truncated at {pos}")
    b = buf[pos]

    def need(n):
        if pos + n > len(buf):
            raise MsgpackError(f"truncated value at {pos}")

    def container(kind, hdr_len, count):
        p = pos + hdr_len
        node = Node(kind, buf[pos:p])
        total = count * 2 if kind == "map" else count
        for _ in range(total):
            child, p = _parse(buf, p)
            node.items.append(child)
        return node, p

    def string(hdr_len, n):
        need(hdr_len + n)
        end = pos + hdr_len + n
        raw = buf[pos:end]
        try:
            text = raw[hdr_len:].decode("utf-8")
        except UnicodeDecodeError as e:
            raise MsgpackError(f"invalid utf-8 string at {pos}") from e
        return Node("str", raw, text), end

    def scalar(kind, n, fmt=None, value=None):
        need(n)
        raw = buf[pos:pos + n]
        if fmt:
            value = struct.unpack(fmt, raw[1:])[0]
        return Node(kind, raw, value), pos + n

    if b <= 0x7F:
        return Node("int", buf[pos:pos + 1], b), pos + 1
    if b >= 0xE0:
        return Node("int", buf[pos:pos + 1], b - 0x100), pos + 1
    if 0x80 <= b <= 0x8F:
        return container("map", 1, b & 0x0F)
    if 0x90 <= b <= 0x9F:
        return container("array", 1, b & 0x0F)
    if 0xA0 <= b <= 0xBF:
        return string(1, b & 0x1F)
    if b == 0xC0:
        return Node("nil", buf[pos:pos + 1], None), pos + 1
    if b in (0xC2, 0xC3):
        return Node("bool", buf[pos:pos + 1], b == 0xC3), pos + 1
    if b in (0xC4, 0xC5, 0xC6):
        w = {0xC4: 1, 0xC5: 2, 0xC6: 4}[b]
        need(1 + w)
        n = int.from_bytes(buf[pos + 1:pos + 1 + w], "big")
        need(1 + w + n)
        end = pos + 1 + w + n
        return Node("bin", buf[pos:end], bytes(buf[pos + 1 + w:end])), end
    if b in (0xC7, 0xC8, 0xC9):
        w = {0xC7: 1, 0xC8: 2, 0xC9: 4}[b]
        need(2 + w)
        n = int.from_bytes(buf[pos + 1:pos + 1 + w], "big")
        need(2 + w + n)
        end = pos + 2 + w + n
        return Node("ext", buf[pos:end], (buf[pos + 1 + w], bytes(buf[pos + 2 + w:end]))), end
    if 0xD4 <= b <= 0xD8:
        n = 1 << (b - 0xD4)
        need(2 + n)
        end = pos + 2 + n
        return Node("ext", buf[pos:end], (buf[pos + 1], bytes(buf[pos + 2:end]))), end
    if b == 0xCA:
        return scalar("float", 5, ">f")
    if b == 0xCB:
        return scalar("float", 9, ">d")
    ints = {0xCC: (2, ">B"), 0xCD: (3, ">H"), 0xCE: (5, ">I"), 0xCF: (9, ">Q"),
            0xD0: (2, ">b"), 0xD1: (3, ">h"), 0xD2: (5, ">i"), 0xD3: (9, ">q")}
    if b in ints:
        n, fmt = ints[b]
        return scalar("int", n, fmt)
    if b in (0xD9, 0xDA, 0xDB):
        w = {0xD9: 1, 0xDA: 2, 0xDB: 4}[b]
        need(1 + w)
        return string(1 + w, int.from_bytes(buf[pos + 1:pos + 1 + w], "big"))
    if b in (0xDC, 0xDD):
        w = 2 if b == 0xDC else 4
        need(1 + w)
        return container("array", 1 + w, int.from_bytes(buf[pos + 1:pos + 1 + w], "big"))
    if b in (0xDE, 0xDF):
        w = 2 if b == 0xDE else 4
        need(1 + w)
        return container("map", 1 + w, int.from_bytes(buf[pos + 1:pos + 1 + w], "big"))
    raise MsgpackError(f"reserved byte 0x{b:02x} at {pos}")


def parse(buf: bytes) -> Node:
    """Parse one complete MessagePack value; trailing bytes are an error."""
    node, end = _parse(buf, 0)
    if end != len(buf):
        raise MsgpackError(f"{len(buf) - end} trailing bytes")
    return node


def encode_str(text: str) -> bytes:
    """Smallest header, as MessagePack-CSharp writes it."""
    data = text.encode("utf-8")
    n = len(data)
    if n < 32:
        return bytes([0xA0 | n]) + data
    if n < 0x100:
        return b"\xd9" + bytes([n]) + data
    if n < 0x10000:
        return b"\xda" + n.to_bytes(2, "big") + data
    return b"\xdb" + n.to_bytes(4, "big") + data


def serialize(node: Node) -> bytes:
    out = []

    def emit(n):
        if n.kind in ("map", "array"):
            out.append(n.raw)
            for c in n.items:
                emit(c)
        elif n.kind == "str" and n.new is not None:
            out.append(encode_str(n.new))
        else:
            out.append(n.raw)

    emit(node)
    return b"".join(out)


def to_py(node: Node):
    """Plain Python value (map keys stay as decoded, bin -> {'$bin': b64}, ext -> {'$ext': ...})."""
    if node.kind == "map":
        it = node.items
        return {_key(to_py(it[i])): to_py(it[i + 1]) for i in range(0, len(it), 2)}
    if node.kind == "array":
        return [to_py(c) for c in node.items]
    if node.kind == "str":
        return node.new if node.new is not None else node.value
    if node.kind == "bin":
        return {"$bin": base64.b64encode(node.value).decode()}
    if node.kind == "ext":
        return {"$ext": node.value[0], "data": base64.b64encode(node.value[1]).decode()}
    return node.value


def _key(k):
    return json.dumps(k, ensure_ascii=False) if isinstance(k, (dict, list)) else k


def iter_strings(node: Node):
    if node.kind in ("map", "array"):
        for c in node.items:
            yield from iter_strings(c)
    elif node.kind == "str":
        yield node


# ---------------------------------------------------------------- master table

@dataclass
class MasterTable:
    root: Node
    rotation: str | None = None   # rotation letter, None for a plain table
    name: str | None = None       # table name from the manifest, if known
    key: str | None = None        # 32-hex cache file name, if known

    def rows(self) -> dict:
        """row_id -> row Node (the array of cells)."""
        if self.root.kind != "map":
            raise MsgpackError("master root is not a map")
        it = self.root.items
        return {to_py(it[i]): it[i + 1] for i in range(0, len(it), 2)}

    def to_dict(self) -> dict:
        return to_py(self.root)

    def plaintext(self) -> bytes:
        return serialize(self.root)

    def encrypt(self) -> bytes:
        return encrypt_bytes(self.plaintext(), self.rotation)


def decrypt_bytes(data: bytes, rotation: str | None) -> bytes:
    r = rotation_amount(rotation, len(data))
    return pkcs7_unpad(_aes_dec(rotate_right(data, r), KEY, IV))


def encrypt_bytes(plaintext: bytes, rotation: str | None) -> bytes:
    ct = _aes_enc(pkcs7_pad(plaintext), KEY, IV)
    return rotate_left(ct, rotation_amount(rotation, len(ct)))


def _plausible_head(pt0: bytes) -> bool:
    return bool(pt0) and (0x80 <= pt0[0] <= 0x8F or pt0[0] in (0xDE, 0xDF))


def load_master(data: bytes, name: str | None = None, key: str | None = None) -> MasterTable:
    """Decrypt and tokenise; tries no rotation first, then the hint, then A..Z."""
    if not data or len(data) % 16:
        raise MsgpackError("length is not a multiple of 16 (not a master table)")
    order = [None]
    hint = KNOWN_ROTATION.get(name or "")
    if hint:
        order.insert(0, hint)
    order += [chr(ord("A") + e) for e in range(26) if chr(ord("A") + e) != hint]
    seen = set()
    last = None
    for letter in order:
        r = rotation_amount(letter, len(data))
        if r in seen:
            continue
        seen.add(r)
        rotated = rotate_right(data, r)
        if not _plausible_head(_aes_dec(rotated[:16], KEY, IV)):
            continue
        try:
            pt = pkcs7_unpad(_aes_dec(rotated, KEY, IV))
            root = parse(pt)
        except (ValueError, MsgpackError) as e:
            last = e
            continue
        # A known table keeps its letter even when r happens to be 0 for this length:
        # after an edit the length (and so r) changes, and the game still rotates.
        return MasterTable(root, letter if (r or (letter and letter == hint)) else None, name, key)
    raise MsgpackError(f"no rotation produced a valid table ({last})")


# ---------------------------------------------------------------- cache directory helpers

def manifest_names(cache_dir: Path) -> dict:
    """cache file name -> {'table': 'UnitMaster', 'path': ..., 'hash': ..., 'size': ...}."""
    out = {}
    for p in Path(cache_dir).iterdir():
        if not p.is_file() or p.stat().st_size > 8_000_000:
            continue
        head = p.read_bytes()[:64].lstrip(b"\xef\xbb\xbf \r\n\t")
        if not head.startswith(b"{"):
            continue
        try:
            doc = json.loads(p.read_text(encoding="utf-8-sig"))
        except (ValueError, UnicodeDecodeError):
            continue
        for a in doc.get("AssetInfos", []) if isinstance(doc, dict) else []:
            for path in a.get("AssetPaths") or []:
                if "/Master/" in path and path.endswith(".bytes"):
                    out[a["Name"]] = {"table": path.rsplit("/", 1)[1][:-6], "path": path,
                                      "hash": a.get("Hash"), "size": a.get("Size"),
                                      "manifest": p.name}
    return out


def iter_masters(cache_dir: Path, names: dict | None = None, tables=None):
    names = manifest_names(cache_dir) if names is None else names
    want = set(tables) if tables else None
    for key, info in sorted(names.items(), key=lambda kv: kv[1]["table"]):
        if want and info["table"] not in want and key not in want:
            continue
        path = Path(cache_dir) / key
        if path.is_file():
            yield key, info, path


# ---------------------------------------------------------------- patching

def parse_edits(doc) -> list[tuple]:
    """Accepts [{"row":1001,"col":1,"value":"..."}] or {"1001": {"1": "..."}} (optionally under "edits")."""
    if isinstance(doc, dict) and "edits" in doc:
        doc = doc["edits"]
    out = []
    if isinstance(doc, list):
        for e in doc:
            out.append((e["row"], int(e["col"]), e["value"], e.get("expect")))
    elif isinstance(doc, dict):
        for row, cols in doc.items():
            for col, value in cols.items():
                out.append((row, int(col), value, None))
    else:
        raise ValueError("edits must be a list or a dict")
    return out


def _find_row(rows: dict, row):
    if row in rows:
        return rows[row]
    for cand in (str(row),) + ((int(row),) if str(row).lstrip("-").isdigit() else ()):
        if cand in rows:
            return rows[cand]
    raise KeyError(f"row {row!r} not found")


def apply_edits(table: MasterTable, edits) -> list[dict]:
    """Replace string cells.  Only str -> str is allowed; 'expect' guards against stale sources."""
    rows = table.rows()
    report = []
    for row, col, value, expect in edits:
        cells = _find_row(rows, row)
        if cells.kind != "array":
            raise ValueError(f"row {row}: not an array")
        if not 0 <= col < len(cells.items):
            raise IndexError(f"row {row}: column {col} out of range ({len(cells.items)})")
        cell = cells.items[col]
        if cell.kind != "str":
            raise TypeError(f"row {row} col {col}: cell is {cell.kind}, only strings can be edited")
        if not isinstance(value, str):
            raise TypeError(f"row {row} col {col}: new value must be a string")
        old = cell.new if cell.new is not None else cell.value
        if expect is not None and old != expect:
            raise ValueError(f"row {row} col {col}: expected {expect!r}, found {old!r}")
        cell.new = None if value == cell.value else value
        report.append({"row": row, "col": col, "old": old, "new": value})
    return report


# ---------------------------------------------------------------- EAST images

def east_decode(data: bytes) -> bytes:
    if data[:4] != EAST_MAGIC:
        raise ValueError("not an EAST file")
    if len(data) < 252:
        raise ValueError("EAST file shorter than 252 bytes is not supported")
    out = bytearray(data)
    mask = EAST_CONST + data[-124:]
    for i in range(128):
        out[i] ^= mask[i]
    return bytes(out)


def east_encode(png: bytes) -> bytes:
    """Inverse of east_decode (the transform is an involution when len >= 252)."""
    if png[:4] != PNG_MAGIC:
        raise ValueError("not a PNG file")
    if len(png) < 252:
        raise ValueError("PNG shorter than 252 bytes is not supported")
    out = bytearray(png)
    mask = EAST_CONST + png[-124:]
    for i in range(128):
        out[i] ^= mask[i]
    return bytes(out)


# ---------------------------------------------------------------- metadata literals

def metadata_literals(path: Path) -> list[str]:
    """String literal table of global-metadata.dat (v27+ 8-byte entries)."""
    data = Path(path).read_bytes()
    if struct.unpack_from("<I", data, 0)[0] != 0xFAB11BAF:
        raise ValueError("bad metadata sanity")
    lit_off, lit_size, dat_off, _dat_size = struct.unpack_from("<4i", data, 8)
    out = []
    for i in range(lit_size // 8):
        length, index = struct.unpack_from("<II", data, lit_off + i * 8)
        out.append(data[dat_off + index:dat_off + index + length].decode("utf-8", "replace"))
    return out


# ---------------------------------------------------------------- commands

def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def cmd_selftest(_args) -> int:
    ok = True
    key, iv = derive_key_iv()
    print("key", key.hex(), "OK" if key.hex() == KEY_HEX else "MISMATCH")
    print("iv ", iv.hex(), "OK" if iv.hex() == IV_HEX else "MISMATCH")
    ok &= key.hex() == KEY_HEX and iv.hex() == IV_HEX
    pt = _aes_dec(EMPTY_TABLE_VECTOR, key, iv)
    print("empty-table vector ->", pt.hex())
    ok &= pt == b"\x80" + b"\x0f" * 15
    sample = parse(b"\x82\x01\x92\xa1a\xcb?\xf0\x00\x00\x00\x00\x00\x00\x02\x90")
    ok &= serialize(sample) == b"\x82\x01\x92\xa1a\xcb?\xf0\x00\x00\x00\x00\x00\x00\x02\x90"
    for letter in (None, "J", "M", "P"):
        blob = encrypt_bytes(b"\x81\x01\xa1x" * 3000, letter)
        ok &= decrypt_bytes(blob, letter) == b"\x81\x01\xa1x" * 3000
    print("selftest:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def cmd_names(args) -> int:
    names = manifest_names(Path(args.cache))
    for key, info in sorted(names.items(), key=lambda kv: kv[1]["table"]):
        present = (Path(args.cache) / key).is_file()
        print(f"{key}\t{info['table']}\t{info['size']}\t{'present' if present else 'missing'}")
    print(f"# {len(names)} master tables", file=sys.stderr)
    return 0


def _load_file(path: Path, names: dict | None):
    key = path.name
    info = (names or {}).get(key, {})
    return load_master(path.read_bytes(), info.get("table"), key)


def cmd_info(args) -> int:
    path = Path(args.file)
    names = manifest_names(Path(args.cache)) if args.cache else manifest_names(path.parent)
    t = _load_file(path, names)
    rows = t.rows()
    widths = sorted({len(r.items) for r in rows.values() if r.kind == "array"})
    print(json.dumps({"file": str(path), "table": t.name, "rotation": t.rotation,
                      "rows": len(rows), "columns": widths, "size": path.stat().st_size},
                     ensure_ascii=False))
    for rid in list(rows)[: args.rows]:
        print(json.dumps({rid: to_py(rows[rid])}, ensure_ascii=False))
    return 0


def cmd_dump(args) -> int:
    src = Path(args.src)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    tables = args.tables.split(",") if args.tables else None
    if src.is_dir():
        names = manifest_names(src)
        items = [(k, i, p) for k, i, p in iter_masters(src, names, tables)]
    else:
        names = manifest_names(src.parent)
        items = [(src.name, names.get(src.name, {"table": src.name}), src)]
    index = []
    for key, info, path in items:
        t = load_master(path.read_bytes(), info.get("table"), key)
        rows = t.to_dict()
        doc = {"table": t.name or key, "key": key, "rotation": t.rotation,
               "sha256": _sha(path.read_bytes()), "rows": rows}
        name = (t.name or key) + ".json"
        (out / name).write_text(json.dumps(doc, ensure_ascii=False, indent=args.indent),
                                encoding="utf-8")
        index.append({"table": t.name, "key": key, "rotation": t.rotation, "rows": len(rows)})
        print(f"{t.name or key}\t{key}\t{t.rotation or '-'}\t{len(rows)}")
    (out / "_index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


def cmd_roundtrip(args) -> int:
    cache = Path(args.cache)
    names = manifest_names(cache)
    ok = bad = missing = 0
    rotated = {}
    nonminimal = 0
    for key, info in sorted(names.items(), key=lambda kv: kv[1]["table"]):
        path = cache / key
        if not path.is_file():
            missing += 1
            continue
        data = path.read_bytes()
        try:
            t = load_master(data, info["table"], key)
            same_plain = t.plaintext() == decrypt_bytes(data, t.rotation)
            same_file = t.encrypt() == data
            for s in iter_strings(t.root):
                if s.raw != encode_str(s.value):
                    nonminimal += 1
        except Exception as e:  # report and continue
            print(f"FAIL {info['table']} {key}: {e}")
            bad += 1
            continue
        if t.rotation:
            rotated[info["table"]] = t.rotation
        if same_plain and same_file:
            ok += 1
        else:
            bad += 1
            print(f"DIFF {info['table']} {key}: plain={same_plain} file={same_file}")
    print(json.dumps({"tables": len(names), "ok": ok, "bad": bad, "missing": missing,
                      "rotated": rotated, "non_minimal_strings": nonminimal}, ensure_ascii=False))
    return 0 if bad == 0 else 1


def cmd_patch(args) -> int:
    src = Path(args.file)
    names = manifest_names(Path(args.cache)) if args.cache else manifest_names(src.parent)
    t = _load_file(src, names)
    if args.table and t.name and args.table != t.name:
        sys.exit(f"lwmaster: {src.name} is {t.name}, not {args.table}")
    edits = parse_edits(json.loads(Path(args.edits).read_text(encoding="utf-8-sig")))
    report = apply_edits(t, edits)
    blob = t.encrypt()
    check = load_master(blob, t.name)
    if check.rotation != t.rotation or check.to_dict() != t.to_dict():
        sys.exit("lwmaster: verification after re-encryption failed")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(blob)
    print(json.dumps({"table": t.name, "rotation": t.rotation, "edits": len(report),
                      "in_size": src.stat().st_size, "out_size": len(blob),
                      "out_sha256": _sha(blob), "out": str(out)}, ensure_ascii=False))
    for r in report:
        print(json.dumps(r, ensure_ascii=False))
    return 0


def cmd_metadata(args) -> int:
    """Check whether seed/salt still exist in a new client's metadata.

    CN 6.6.0 keeps both in the string-literal table (decrypt guide §3.3).  GL 1.58.0 does not:
    the salt sits in the field/parameter default-value data (a C# const), so this command
    scans the raw file instead of relying on one section layout.
    """
    import re

    data = Path(args.metadata).read_bytes()
    seed_hits = [m.start() for m in re.finditer(re.escape(SEED.encode()), data)]
    salt_hits = [m.start() for m in re.finditer(re.escape(SALT.encode()), data)]
    print(f"size: {len(data)}  sanity: 0x{struct.unpack_from('<I', data, 0)[0]:08x}  "
          f"version: {struct.unpack_from('<i', data, 4)[0]}")
    print("seed occurrences:", seed_hits[:5])
    print("salt occurrences:", salt_hits[:5])
    try:
        lits = metadata_literals(Path(args.metadata))
        print(f"string-literal table: {len(lits)} entries; seed literal: {SEED in lits}; "
              f"salt literal: {SALT in lits}")
    except Exception as e:  # layout differs between Unity versions
        print("string-literal table not readable with the v27+ layout:", e)
    if salt_hits:
        print("salt unchanged -> key/iv =", KEY_HEX, IV_HEX,
              "(confirm with an empty-table file: `info` or `roundtrip` on a fresh cache)")
        return 0
    print("salt NOT found. 80-char alphanumeric runs (candidates):")
    for m in list(re.finditer(rb"(?<![A-Za-z0-9])[A-Za-z0-9]{80}(?![A-Za-z0-9])", data))[:50]:
        print("  ", m.start(), m.group().decode())
    print("confirm via MasterMsgPack$$MakeAES / GenerateEncryptionKey in Ghidra (decrypt guide §6)")
    return 1


def cmd_east(args) -> int:
    data = Path(args.src).read_bytes()
    out = east_decode(data) if args.command == "east-decode" else east_encode(data)
    Path(args.out).write_bytes(out)
    print(f"{args.src} -> {args.out} ({len(out)} B)")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="lwmaster", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)

    sub.add_parser("selftest", help="check constants, vectors and the tokeniser")

    p = sub.add_parser("names", help="list master tables from the cache manifest")
    p.add_argument("cache")

    p = sub.add_parser("info", help="show rotation, size and first rows of one table file")
    p.add_argument("file")
    p.add_argument("--cache", help="cache dir with the manifest (default: the file's folder)")
    p.add_argument("--rows", type=int, default=3)

    p = sub.add_parser("dump", help="decrypt tables to JSON")
    p.add_argument("src", help="cache dir or a single table file")
    p.add_argument("-o", "--out", required=True)
    p.add_argument("--tables", help="comma-separated table names or keys")
    p.add_argument("--indent", type=int, default=None)

    p = sub.add_parser("roundtrip", help="decrypt + re-encrypt every table, compare bytes")
    p.add_argument("cache")

    p = sub.add_parser("patch", help="replace string cells and re-encrypt")
    p.add_argument("file", help="encrypted table file (32-hex name)")
    p.add_argument("edits", help="JSON edits")
    p.add_argument("-o", "--out", required=True)
    p.add_argument("--cache", help="cache dir with the manifest (default: the file's folder)")
    p.add_argument("--table", help="refuse unless the file is this table")

    p = sub.add_parser("metadata", help="check seed/salt in a global-metadata.dat")
    p.add_argument("metadata")

    for name in ("east-decode", "east-encode"):
        p = sub.add_parser(name, help="EAST <-> PNG")
        p.add_argument("src")
        p.add_argument("out")

    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    handler = {"selftest": cmd_selftest, "names": cmd_names, "info": cmd_info, "dump": cmd_dump,
               "roundtrip": cmd_roundtrip, "patch": cmd_patch, "metadata": cmd_metadata,
               "east-decode": cmd_east, "east-encode": cmd_east}[args.command]
    return handler(args)


if __name__ == "__main__":
    sys.exit(main())
