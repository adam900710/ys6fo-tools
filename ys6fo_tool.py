#!/usr/bin/env python3
"""Falcom Ys engine (Ys VI / Felghana / Origin) .na/.ni/.nu archive + .xso text tool.

Python port of Luigi Auriemma's ysext 0.1.3b and xsoext 0.1.1b
(Copyright 2008,2009 Luigi Auriemma, GPLv2). This port is licensed under the
GNU GPL, version 2 or (at your option) any later version; see LICENSE.
Never modifies the input archives or the game directory.

Usage:
  ys6fo_tool.py info     <file.ni>
  ys6fo_tool.py list     <file.ni>                      (.na not needed)
  ys6fo_tool.py extract  <file.ni> <outdir> [glob]      (reads sibling .na; glob vs "dir/name.ext", no .Z)
  ys6fo_tool.py xso2txt  <xso file or dir> <out.txt>
  ys6fo_tool.py patch-cast <file.ni> <out-prefix> <CAST_ID> <name>
      writes <out-prefix>.ni/.na with that cast record renamed (never edits in place)
"""
import fnmatch
import os
import struct
import sys
import zlib

NNI_SIGN = 0x00494E4E  # b"NNI\0"
HDR = struct.Struct("<4I")    # sign, tot, namesz, zero
ENT = struct.Struct("<4I")    # num, size, offset, nameoff


def ni_crypt(data: bytes, sign: int = -1) -> bytes:
    """Port of ys_ni_decrypt (sign=-1) / ys_ni_encrypt (sign=+1)."""
    num = 0x7C53F961
    out = bytearray(len(data))
    for i, b in enumerate(data):
        num = (num * 0x3D09) & 0xFFFFFFFF
        out[i] = (b + sign * ((num >> 16) & 0xFF)) & 0xFF
    return bytes(out)


def read_ni(path):
    with open(path, "rb") as f:
        raw = f.read()
    sign, tot, namesz, zero = HDR.unpack_from(raw, 0)
    if sign != NNI_SIGN:
        raise SystemExit(f"wrong signature 0x{sign:08x} in {path}")
    ent_end = HDR.size + ENT.size * tot
    ents = ni_crypt(raw[HDR.size:ent_end])
    names = ni_crypt(raw[ent_end:ent_end + namesz])
    entries = []
    for i in range(tot):
        num, size, off, nameoff = ENT.unpack_from(ents, i * ENT.size)
        if nameoff > namesz:
            continue  # ysext skips these too
        end = names.find(b"\0", nameoff)
        name = names[nameoff:end if end >= 0 else None]
        entries.append((num, size, off, nameoff, name.decode("cp932", "replace")))
    return (tot, namesz, zero, len(raw) - ent_end - namesz), entries


def safe_path(outdir, name):
    rel = os.path.normpath(name.replace("\\", "/")).lstrip("/")
    if rel.startswith(".."):
        raise SystemExit(f"refusing unsafe path in archive: {name!r}")
    return os.path.join(outdir, rel)


def cmd_info(ni):
    (tot, namesz, zero, trailing), ents = read_ni(ni)
    print(f"entries={tot} usable={len(ents)} namesz={namesz} zero_field={zero} "
          f"trailing_bytes={trailing}")
    na = os.path.splitext(ni)[0] + ".na"
    if os.path.exists(na):
        print(f"{na}: {os.path.getsize(na)} bytes; "
              f"max(offset+size) = {max((e[1] + e[2] for e in ents), default=0)}")


def cmd_list(ni):
    _, ents = read_ni(ni)
    print("  number   data_size  offset   nameoff  filename")
    for num, size, off, nameoff, name in ents:
        print(f"  {num:08x} {size:<10d} {off:08x} {nameoff:08x} {name}")


def cmd_extract(ni, outdir, pattern=None):
    _, ents = read_ni(ni)
    na = os.path.splitext(ni)[0] + ".na"
    ok = bad = 0
    with open(na, "rb") as f:
        for num, size, off, nameoff, name in ents:
            shown = name[:-2] if name.lower().endswith(".z") else name
            if pattern and not fnmatch.fnmatch(shown.replace("\\", "/").lower(),
                                               pattern.lower()):
                continue
            f.seek(off)
            blob = f.read(size)
            out_name = name
            if name.lower().endswith(".z"):
                if size < 8:
                    continue
                crc, usize = struct.unpack_from("<II", blob)
                try:
                    blob = zlib.decompress(blob[8:])
                except zlib.error as e:
                    print(f"  ZLIB FAIL {name}: {e}")
                    bad += 1
                    continue
                if zlib.crc32(blob) != crc or len(blob) != usize:
                    print(f"  bad CRC/size {name}")
                out_name = name[:-2]
            dest = safe_path(outdir, out_name)
            os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
            with open(dest, "wb") as o:
                o.write(blob)
            ok += 1
    print(f"{ok} files extracted, {bad} failed")


# ---- in-place entry replacement (new, not in ysext) ----

def replace_entry(ni, name_glob, new_data, out_prefix):
    """Write <out_prefix>.ni/.na = copy of <ni>/<na> with one ".Z" entry replaced.

    The new zlib blob must fit in the old slot, so the .na layout (all other
    offsets) is unchanged; only that entry's size field in the index changes.
    """
    na = os.path.splitext(ni)[0] + ".na"
    with open(ni, "rb") as f:
        raw = f.read()
    sign, tot, namesz, zero = HDR.unpack_from(raw, 0)
    ent_end = HDR.size + ENT.size * tot
    table = bytearray(ni_crypt(raw[HDR.size:ent_end]))
    _, ents = read_ni(ni)
    hits = [e for e in ents if fnmatch.fnmatch(e[4].lower(), name_glob.lower())]
    if len(hits) != 1:
        raise SystemExit(f"{name_glob!r} matched {len(hits)} entries, need exactly 1")
    num, size, off, nameoff, name = hits[0]
    if not name.lower().endswith(".z"):
        raise SystemExit("only compressed (.Z) entries are supported")
    comp = zlib.compress(new_data, 9)
    blob = struct.pack("<II", zlib.crc32(new_data), len(new_data)) + comp
    if len(blob) > size:
        raise SystemExit(f"new blob {len(blob)} bytes > old slot {size} bytes")
    # locate the entry's record in the table and update its size field
    idx = next(i for i in range(tot)
               if ENT.unpack_from(table, i * ENT.size)[2:4] == (off, nameoff))
    ENT.pack_into(table, idx * ENT.size, num, len(blob), off, nameoff)
    with open(out_prefix + ".ni", "wb") as f:
        f.write(raw[:HDR.size] + ni_crypt(bytes(table), +1) + raw[ent_end:])
    import shutil
    shutil.copyfile(na, out_prefix + ".na")
    with open(out_prefix + ".na", "r+b") as f:
        f.seek(off)
        f.write(blob + b"\0" * (size - len(blob)))
    print(f"replaced {name}: {size} -> {len(blob)} bytes at 0x{off:08x}")


def read_entry(ni, name_glob):
    na = os.path.splitext(ni)[0] + ".na"
    _, ents = read_ni(ni)
    hits = [e for e in ents if fnmatch.fnmatch(e[4].lower(), name_glob.lower())]
    if len(hits) != 1:
        raise SystemExit(f"{name_glob!r} matched {len(hits)} entries")
    _, size, off, _, name = hits[0]
    with open(na, "rb") as f:
        f.seek(off)
        blob = f.read(size)
    return zlib.decompress(blob[8:]) if name.lower().endswith(".z") else blob


CAST_REC, CAST_HDR, CAST_NAME_OFF, CAST_NAME_LEN = 512, 16, 16, 104


def cmd_patch_cast(ni, out_prefix, cast_id, new_name):
    """Set the display name of a CASTINFO.DAT record (e.g. CAST_C210 -> ドギ)."""
    data = bytearray(read_entry(ni, "misc\\castinfo.dat.z"))
    n = (len(data) - CAST_HDR) // CAST_REC
    for i in range(n):
        base = CAST_HDR + i * CAST_REC
        if data[base:base + 32].split(b"\0")[0].decode("ascii", "replace") == cast_id:
            enc = new_name.encode("cp932")
            if len(enc) >= CAST_NAME_LEN:
                raise SystemExit("name too long")
            o = base + CAST_NAME_OFF
            old = bytes(data[o:o + CAST_NAME_LEN]).split(b"\0")[0]
            # touch only the bytes the old name occupied (plus its NUL if the
            # new name is longer); leave any stale bytes after the NUL alone
            span = max(len(old), len(enc) + 1)
            data[o:o + span] = enc + b"\0" * (span - len(enc))
            print(f"{cast_id}: {old.decode('cp932', 'replace')!r} -> {new_name!r}")
            break
    else:
        raise SystemExit(f"{cast_id} not found")
    replace_entry(ni, "misc\\castinfo.dat.z", bytes(data), out_prefix)


# ---- XSO (port of xsoext 'e' operation) ----

def xso_to_text(path, display):
    with open(path, "rb") as f:
        d = f.read()
    if len(d) < 0x24 or d[:4] != b"XSR\0":
        return None
    hdr = struct.unpack_from("<8I", d, 4)   # 6 header ints, tot1, tot2
    tot1, tot2 = hdr[6], hdr[7]
    p = 4 + 32
    text = p + 4 * tot1 + 4 * tot2
    if text > len(d):
        return None
    lines = [f"file:{display}", "header:" + "".join(f"{n} " for n in
             (struct.unpack_from("<6i", d, 4) + (tot1, tot2))),
             "data:" + "".join(f"{n} " for n in struct.unpack_from(f"<{tot1}i", d, p))]
    offs = struct.unpack_from(f"<{tot2}I", d, p + 4 * tot1)
    for i, o in enumerate(offs):
        end = d.find(b"\0", text + o)
        lines.append(f"{i}:" + d[text + o:end if end >= 0 else None].decode("cp932", "replace"))
    return "\r\n".join(lines) + "\r\n\r\n"


def cmd_xso2txt(src, out):
    n = 0
    with open(out, "w", encoding="utf-8", newline="") as o:
        files = []
        if os.path.isdir(src):
            for root, _, fs in os.walk(src):
                files += [os.path.join(root, x) for x in sorted(fs)]
        else:
            files = [src]
        for fp in files:
            if not fp.lower().endswith(".xso"):
                continue
            t = xso_to_text(fp, os.path.relpath(fp, src) if os.path.isdir(src) else fp)
            if t:
                o.write(t)
                n += 1
    print(f"{n} XSO files written to {out} (text is UTF-8, decoded from cp932)")


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 1
    op, a = argv[1], argv[2:]
    if op == "info":
        cmd_info(a[0])
    elif op == "list":
        cmd_list(a[0])
    elif op == "extract" and len(a) >= 2:
        cmd_extract(a[0], a[1], a[2] if len(a) > 2 else None)
    elif op == "patch-cast" and len(a) == 4:
        cmd_patch_cast(*a)
    elif op == "xso2txt" and len(a) == 2:
        cmd_xso2txt(a[0], a[1])
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
