#!/usr/bin/env python3
"""Falcom Ys engine (Ys VI / Felghana / Origin) .na/.ni/.nu archive + .xso text tool.

Python port of Luigi Auriemma's ysext 0.1.3b and xsoext 0.1.1b
(Copyright 2008,2009 Luigi Auriemma, GPLv2). This port is licensed under the
GNU GPL, version 2 or (at your option) any later version; see LICENSE.

Usage:
  ys6fo_tool.py ysf-patch <Felghana game folder>
      Ys: The Oath in Felghana (Steam): make the game Japanese, in place
  ys6fo_tool.py ys6-patch <Ys VI game folder>
      Ys VI (Steam): make the game Japanese, in place (follows ys6_patch_map.json)
  ys6fo_tool.py yso-patch <Ys Origin game folder>
      Ys Origin (Steam): make the game Japanese, in place
    These change the game folder; every replaced or moved file is kept as <name>.backup.
    Close the game first.

  ys6fo_tool.py info     <file.ni>
  ys6fo_tool.py list     <file.ni>                      (.na not needed)
  ys6fo_tool.py extract  <file.ni> <outdir> [glob]      (reads sibling .na; glob vs "dir/name.ext", no .Z)
  ys6fo_tool.py xso2txt  <xso file or dir> <out.txt>
    These only read.
"""
import fnmatch
import json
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


# ---- entry replacement and in-place patching (new, not in ysext) ----

def replace_entries(ni, replacements, out_prefix):
    """Batch version of replace_entry: {entry name: new uncompressed data}.

    Writes <out_prefix>.ni/.na once. Every entry must be a ".Z" entry. Entries
    that fit their old slot are rewritten in place; the rest are appended to the
    end of the .na. Returns {name: (old_size, new_size, new_offset, "in place"|"appended")}.
    """
    import shutil
    na = os.path.splitext(ni)[0] + ".na"
    with open(ni, "rb") as f:
        raw = f.read()
    sign, tot, namesz, zero = HDR.unpack_from(raw, 0)
    ent_end = HDR.size + ENT.size * tot
    table = bytearray(ni_crypt(raw[HDR.size:ent_end]))
    _, ents = read_ni(ni)
    byname = {e[4]: e for e in ents}
    idx_of = {ENT.unpack_from(table, i * ENT.size)[2:4]: i for i in range(tot)}
    eof, writes, stats = os.path.getsize(na), [], {}
    for name, data in replacements.items():
        if name not in byname:
            raise SystemExit(f"no such entry: {name}")
        num, size, off, nameoff, _ = byname[name]
        if not name.lower().endswith(".z"):
            raise SystemExit("only compressed (.Z) entries are supported")
        blob = struct.pack("<II", zlib.crc32(data), len(data)) + zlib.compress(data, 9)
        if len(blob) <= size:
            new_off, payload, where = off, blob + b"\0" * (size - len(blob)), "in place"
        else:
            new_off, payload, where = eof, blob, "appended"
            eof += len(blob)
        if new_off + len(payload) > 0xFFFFFFFF:
            raise SystemExit("archive would exceed 4 GiB")
        ENT.pack_into(table, idx_of[(off, nameoff)] * ENT.size, num, len(blob), new_off, nameoff)
        writes.append((new_off, payload))
        stats[name] = (size, len(blob), new_off, where)
    with open(out_prefix + ".ni", "wb") as f:
        f.write(raw[:HDR.size] + ni_crypt(bytes(table), +1) + raw[ent_end:])
    shutil.copyfile(na, out_prefix + ".na")
    with open(out_prefix + ".na", "r+b") as f:
        for new_off, payload in writes:
            f.seek(new_off)
            f.write(payload)
    return stats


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
# MENU\OPBTN.DDS is uncompressed 512x512 32-bit ARGB. In the English overlay's copy,
# rows 418-445 hold the "Voice Volume" button and rows 446-511 the four "BGM Type"
# buttons (Oath/PC-88/X68K/Custom); the Japanese base texture has both areas blank.
OPBTN_W, OPBTN_BYTES_PER_PX, OPBTN_FIRST_ROW = 512, 4, 418


def castinfo_with_name(data, cast_id, old_name, new_name):
    """CASTINFO.DAT with the display name of one cast record changed (e.g. CAST_C210: Dogi -> ドギ)."""
    data = bytearray(data)
    for i in range((len(data) - CAST_HDR) // CAST_REC):
        base = CAST_HDR + i * CAST_REC
        if data[base:base + 32].split(b"\0")[0].decode("ascii", "replace") == cast_id:
            o = base + CAST_NAME_OFF
            old = bytes(data[o:o + CAST_NAME_LEN]).split(b"\0")[0]
            if old != old_name.encode("cp932"):
                raise SystemExit(f"{cast_id} is {old.decode('cp932', 'replace')!r}, expected {old_name!r}: already patched?")
            enc = new_name.encode("cp932")
            span = max(len(old), len(enc) + 1)   # touch only the old name's bytes (plus a NUL if longer)
            data[o:o + span] = enc + b"\0" * (span - len(enc))
            return bytes(data)
    raise SystemExit(f"{cast_id} not found")


def opbtn_with_buttons(base, overlay):
    """The Japanese OPBTN.DDS with the Voice Volume and BGM Type buttons copied in from the overlay's."""
    stride = OPBTN_W * OPBTN_BYTES_PER_PX
    if (len(base) != len(overlay) or base[:4] != b"DDS " or base[:128] != overlay[:128]
            or struct.unpack_from("<III", base, 12)[0:2] != (OPBTN_W, OPBTN_W)
            or struct.unpack_from("<I", base, 88)[0] != 32
            or len(base) != 128 + OPBTN_W * stride):
        raise SystemExit("OPBTN.DDS layouts differ from the expected 512x512 32-bit ARGB")
    start = 128 + OPBTN_FIRST_ROW * stride
    if base[start:] == overlay[start:]:
        raise SystemExit("the Voice Volume and BGM Type buttons are already present: already patched?")
    return base[:start] + overlay[start:]


def install_with_backup(items):
    """items: [(target, new file or None)]. Every existing target is renamed to <target>.backup and
    the new file (already written under a temporary name) takes its place; with None the target is
    only moved aside. Nothing is touched if a .backup already exists; if a step fails, all the
    renames are undone."""
    import shutil
    for target, _ in items:
        if os.path.exists(target + ".backup"):
            raise SystemExit(f"{target}.backup already exists: the game looks patched already. "
                             "Restore or delete the .backup files first to run it again.")
    done = []
    try:
        for target, new in items:
            if os.path.exists(target):
                os.rename(target, target + ".backup")
                done.append((target + ".backup", target))
                if new:
                    shutil.copymode(target + ".backup", new)
            if new:
                os.rename(new, target)
                done.append((target, new))
    except BaseException:
        for current, original in reversed(done):
            os.rename(current, original)
        raise


def _check_not_patched(paths):
    for target in paths:
        if os.path.exists(target + ".backup"):
            raise SystemExit(f"{target}.backup already exists: the game looks patched already. "
                             "Restore or delete the .backup files first to run it again.")


def _remove(*paths):
    for p in paths:
        if os.path.exists(p):
            os.remove(p)


def cmd_ysf_patch(game_dir):
    """Ys: The Oath in Felghana (Steam): make the game Japanese, in place.

      - release/data_us.* (the English overlay) is moved aside, so the game runs on the Japanese data;
      - release/data.ni and data.na get Dogi's name label fixed (the Japanese data has it in English)
        and the Option-screen buttons that only exist in the overlay's artwork (BGM type, voice volume).
    Every file that is replaced or moved aside is kept as <name>.backup. The new files are built
    first and swapped in with renames, so a failure leaves the game folder as it was."""
    rel = game_dir.rstrip("/") + "/release/"
    need = ("data.ni", "data.na", "data_us.ni", "data_us.na")
    _check_not_patched([rel + f for f in need + ("data_us.nu",)])
    for f in need:
        if not os.path.exists(rel + f):
            hint = " (already patched?)" if os.path.exists(rel + f + ".backup") else ""
            raise SystemExit(f"{rel + f} not found{hint}: is that the Felghana game folder?")
    names = {e[4].lower(): e[4] for e in read_ni(rel + "data.ni")[1]}
    cast, opbtn = "misc\\castinfo.dat.z", "menu\\opbtn.dds.z"
    if cast not in names or opbtn not in names:
        raise SystemExit("data.ni does not look like the Felghana data")
    new_cast = castinfo_with_name(read_entry(rel + "data.ni", cast), "CAST_C210", "Dogi", "ドギ")
    new_opbtn = opbtn_with_buttons(read_entry(rel + "data.ni", opbtn), read_entry(rel + "data_us.ni", opbtn))
    tmp = rel + "data_ysf_tmp"
    try:
        replace_entries(rel + "data.ni", {names[cast]: new_cast, names[opbtn]: new_opbtn}, tmp)
        install_with_backup([(rel + "data.ni", tmp + ".ni"), (rel + "data.na", tmp + ".na")]
                            + [(rel + "data_us." + x, None) for x in ("ni", "na", "nu")])
    finally:
        _remove(tmp + ".ni", tmp + ".na")
    print("Ys: The Oath in Felghana is patched. Changed or moved aside (originals kept as .backup):")
    print("  release/data.ni  release/data.na  release/data_us.ni  release/data_us.na  release/data_us.nu")


def cmd_yso_patch(game_dir):
    """Ys Origin (Steam): make the game Japanese, in place.

      - release/data_us.* (the English overlay) is moved aside; without it the game runs in Japanese;
      - release/en_pro.avi, the prologue movie the exe plays in every language but the European
        ones, is replaced by a copy of yso_pro.avi (same audio, Japanese subtitles).
    Every file that is replaced or moved aside is kept as <name>.backup."""
    import shutil
    rel = game_dir.rstrip("/") + "/release/"
    movie, jp_movie = rel + "en_pro.avi", rel + "yso_pro.avi"
    overlay = [rel + "data_us." + x for x in ("ni", "na", "nu")]
    _check_not_patched([movie] + overlay)
    for f in [game_dir.rstrip("/") + "/yso_win.exe", movie, jp_movie] + overlay:
        if not os.path.exists(f):
            raise SystemExit(f"{f} not found: is that the Ys Origin game folder?")
    tmp = movie + ".tmp"
    try:
        shutil.copyfile(jp_movie, tmp)
        install_with_backup([(movie, tmp)] + [(f, None) for f in overlay])
    finally:
        _remove(tmp)
    print("Ys Origin is patched. Changed or moved aside (originals kept as .backup):")
    print("  release/en_pro.avi  release/data_us.ni  release/data_us.na  release/data_us.nu")
    print("The ending credits stay English (no Japanese version ships with the game).")


# ---- XSO raw parse/build (strings kept as raw bytes, never re-encoded) ----

def xso_parse_raw(b):
    """-> (header 8 words, code words, [raw string bytes]) or None if not an XSO."""
    if len(b) < 36 or b[:4] != b"XSR\0":
        return None
    hdr = struct.unpack_from("<8I", b, 4)
    t1, t2 = hdr[6], hdr[7]
    code = list(struct.unpack_from(f"<{t1}I", b, 36))
    text = 36 + 4 * t1 + 4 * t2
    offs = struct.unpack_from(f"<{t2}I", b, 36 + 4 * t1)
    return hdr, code, [b[text + o:b.index(b"\0", text + o)] for o in offs]


def xso_build(hdr, code, strings):
    offs, pool, o = [], b"", 0
    for s in strings:
        offs.append(o)
        pool += s + b"\0"
        o += len(s) + 1
    pool += b"\0" * (-len(pool) % 4)
    hdr = list(hdr)
    hdr[6], hdr[7] = len(code), len(strings)
    return (b"XSR\0" + struct.pack("<8I", *hdr) + struct.pack(f"<{len(code)}I", *code)
            + struct.pack(f"<{len(offs)}I", *offs) + pool)


# ---- Ys VI (Steam): Japanese text for the English overlay, from a static map ----

YS6_MAP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ys6_patch_map.json")


def build_merged_script(rec, po, pb, jp_name):
    """The overlay script po with its text references re-pointed to Japanese lines of pb.

    po/pb are (header, code, strings); rec is one "merge" record of the map. Only code operand
    values change (text, speaker label, choice label -> an appended Japanese string, or "no
    label"), never the code length. Returns (new code, new strings)."""
    n = len(po[2])
    code, strs = list(po[1]), list(po[2]) + [pb[2][i] for i in rec["append"]]
    for q, k in rec["rewrite"]:
        code[q] = n + k
    for q in rec["label_none"]:
        code[q] = 0xFFFFFFFF
    for j, i in rec["in_place"]:
        strs[j] = pb[2][i]
    for j, ix, kf, kt in rec["items"]:  # item message: Japanese template with another item's name
        strs[j] = pb[2][ix].replace(jp_name(kf), jp_name(kt), 1)
    for j in rec["blank"]:
        strs[j] = b""
    return code, strs


def ys6_patch_data(release_dir, out_prefix, m):
    """Write <out_prefix>.ni/.na/.nu: the Steam overlay data_us.* showing Japanese text and art.

    Follows the static map made for one specific Steam overlay: entries that are only
    translation are swapped for the Japanese ones, and scripts that carry Steam additions keep
    the overlay's code with their text references re-pointed to the Japanese lines. Refuses to
    run unless the archive files' SHA-256 match the ones the map was made for. The game data in
    release_dir is only read."""
    import hashlib
    import shutil
    rd = release_dir.rstrip("/") + "/"
    bad = []
    for fn, want in m["files"].items():
        if not os.path.exists(rd + fn):
            bad.append(f"{fn}: missing")
            continue
        h = hashlib.sha256()
        with open(rd + fn, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        if h.hexdigest() != want:
            bad.append(f"{fn}: checksum differs from the one the map was made for")
    if bad:
        raise SystemExit("these are not the Steam Ys VI files the map was made for:\n  " + "\n  ".join(bad))
    arch = {nm: {e[4]: e for e in read_ni(rd + nm + ".ni")[1]} for nm in ("data", "data_1201", "data_a00")}
    ov_ni = rd + "data_us.ni"
    ov_ents = read_ni(ov_ni)[1]
    ov_by = {e[4]: e for e in ov_ents}

    def blob(ni, e):
        with open(os.path.splitext(ni)[0] + ".na", "rb") as f:
            f.seek(e[2])
            return f.read(e[1])

    def get(src, name, want_crc):
        d = zlib.decompress(blob(rd + src + ".ni", arch[src][name])[8:])
        if zlib.crc32(d) != want_crc:
            raise SystemExit(f"{src}: {name} does not match the map")
        return d

    def overlay(name, want_crc):
        d = zlib.decompress(blob(ov_ni, ov_by[name])[8:])
        if zlib.crc32(d) != want_crc:
            raise SystemExit(f"data_us: {name} does not match the map")
        return d

    eff = {}  # effective base: later archives override earlier ones
    for nm in ("data", "data_1201", "data_a00"):
        for n in arch[nm]:
            eff[n] = nm
    inv = get(eff["MISC\\INVINFO.DAT.Z"], "MISC\\INVINFO.DAT.Z", m["invinfo_crc"])
    rs = struct.unpack_from("<I", inv, 8)[0]
    jp_name = lambda k: inv[16 + k * rs:16 + k * rs + 52].split(b"\0")[0]
    repl = {}
    for name, src, src_crc, ov_crc, frm in m["japanese"]:
        if struct.unpack_from("<I", blob(ov_ni, ov_by[name]))[0] != ov_crc:
            raise SystemExit(f"data_us: {name} does not match the map")
        repl[name] = get(src, frm or name, src_crc)
    for rec in m["merge"]:
        name = rec["name"]
        po = xso_parse_raw(overlay(name, rec["ov_crc"]))
        pb = xso_parse_raw(get(rec["src"], name, rec["src_crc"]))
        code, strs = build_merged_script(rec, po, pb, jp_name)
        repl[name] = xso_build(po[0], code, strs)
    ordered = {e[4]: repl[e[4]] for e in ov_ents if e[4] in repl}
    stats = replace_entries(ov_ni, ordered, out_prefix)
    nu = rd + "data_us.nu"
    if os.path.exists(nu):
        shutil.copyfile(nu, out_prefix + ".nu")
    grown = sum(1 for v in stats.values() if v[3] == "appended")
    print(f"{len(m['japanese'])} entries replaced by the Japanese data, {len(m['merge'])} scripts merged; "
          f"{len(ordered)} entries rewritten ({grown} appended, {len(ordered) - grown} in place)")


# ---- Ys VI (Steam): Japanese UI text and font fix for the exe, from a static map ----

def ys6_patch_exe(steam_exe, out_exe, m):
    """Write a patched copy of a Steam Ys VI exe: Japanese UI text and the font fix.

    The Steam exe has only English for its built-in UI text (menu help lines, shop prompts, ...);
    the map holds the original Japanese text for each string (no DLsite exe needed).
      - the Japanese strings are put into a new read-only section (".jpstr", appended to the file
        and added to the PE headers) and every pointer to the English string is redirected to
        them; the original English strings are not touched;
      - a 2-byte change makes the exe always use MS PGothic with the Shift-JIS charset, so
        release/im04.dt and im04.fot no longer have to be moved away.
    The Steam exe is checked against the SHA-256 the map was made for; the output file must not
    exist yet. The input is only read."""
    import hashlib
    sha = lambda b: hashlib.sha256(b).hexdigest()
    with open(steam_exe, "rb") as f:
        data = bytearray(f.read())
    entry = m["steam"].get(sha(bytes(data)))
    if entry is None:
        raise SystemExit("this Steam exe is not one the map was made for (ys6_win.exe or ys6_win_dx9.exe, unmodified)")
    if os.path.exists(out_exe):
        raise SystemExit(f"{out_exe} already exists; not overwriting")

    def check_english(off, crc):
        if zlib.crc32(bytes(data[off:data.index(b"\0", off)])) != crc:
            raise SystemExit(f"unexpected bytes at {off:#x}")

    for off, old, new, note in entry["patches"]:                 # 1. byte patches
        old, new = bytes.fromhex(old), bytes.fromhex(new)
        if bytes(data[off:off + len(old)]) != old:
            raise SystemExit(f"unexpected bytes at {off:#x}")
        data[off:off + len(new)] = new
    if entry["relocate"]:                                        # 2. the Japanese strings go into a new section
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        nsec = struct.unpack_from("<H", data, pe + 6)[0]
        opt = pe + 24
        sec_table = opt + struct.unpack_from("<H", data, pe + 20)[0]
        image_base = struct.unpack_from("<I", data, opt + 28)[0]
        sec_align, file_align = struct.unpack_from("<II", data, opt + 32)
        headers_size = struct.unpack_from("<I", data, opt + 60)[0]
        hdr_end = sec_table + 40 * nsec
        if hdr_end + 40 > headers_size or any(data[hdr_end:hdr_end + 40]):
            raise SystemExit("no room for another section header")
        up = lambda x, a: (x + a - 1) // a * a
        end_va = end_raw = 0
        for k in range(nsec):
            vsize, va, rsize, roff = struct.unpack_from("<IIII", data, sec_table + 40 * k + 8)
            end_va, end_raw = max(end_va, va + (vsize or rsize)), max(end_raw, roff + rsize)
        new_va = up(end_va, sec_align)
        if end_raw != len(data) or len(data) % file_align:
            raise SystemExit("unexpected data after the last section")
        blob = bytearray()
        for en_off, en_va, en_crc, jp_text, ptrs in entry["relocate"]:
            check_english(en_off, en_crc)
            new_ptr = image_base + new_va + len(blob)
            text = jp_text.encode("cp932") + b"\0"
            blob += text + b"\0" * (-len(text) % 4)
            for q in ptrs:
                if struct.unpack_from("<I", data, q)[0] != en_va:
                    raise SystemExit(f"unexpected pointer at {q:#x}")
                struct.pack_into("<I", data, q, new_ptr)
        raw_size = up(len(blob), file_align)
        struct.pack_into("<8sIIIIIIHHI", data, hdr_end, b".jpstr", len(blob), new_va, raw_size,
                         len(data), 0, 0, 0, 0, 0x40000040)     # initialized data, readable
        struct.pack_into("<H", data, pe + 6, nsec + 1)
        struct.pack_into("<I", data, opt + 56, up(new_va + len(blob), sec_align))      # SizeOfImage
        struct.pack_into("<I", data, opt + 8, struct.unpack_from("<I", data, opt + 8)[0] + raw_size)
        data += blob + b"\0" * (raw_size - len(blob))
    with open(out_exe, "wb") as f:
        f.write(data)
    print(f"{entry['name']}: {len(entry['relocate'])} Japanese strings in a new section, "
          f"{len(entry['patches'])} byte patch(es) -> {out_exe}")


def cmd_ys6_patch(game_dir, map_path=YS6_MAP):
    """Ys VI (Steam): make the game Japanese, in place.

      release/data_us.*              the overlay with Japanese text and art (the Steam additions kept)
      ys6_win.exe, ys6_win_dx9.exe   Japanese built-in UI text and the font fix
    Every replaced file is kept as <name>.backup. Everything is checked against the SHA-256 values in
    ys6_patch_map.json first; the new files are built under temporary names and swapped in with
    renames, so a failure leaves the game folder as it was."""
    import hashlib
    with open(map_path, encoding="utf-8") as f:
        m = json.load(f)
    if m.get("format") != 4:
        raise SystemExit("unsupported map format")
    gd = game_dir.rstrip("/") + "/"
    exes = ("ys6_win.exe", "ys6_win_dx9.exe")
    _check_not_patched([gd + n for n in exes] + [gd + "release/data_us." + x for x in ("ni", "na", "nu")])
    for name in exes:
        if not os.path.exists(gd + name):
            hint = " (already patched?)" if os.path.exists(gd + name + ".backup") else ""
            raise SystemExit(f"{name} not found in {game_dir}{hint}: is that the Ys VI game folder?")
        with open(gd + name, "rb") as f:
            if hashlib.sha256(f.read()).hexdigest() not in m["exe"]["steam"]:
                raise SystemExit(f"{name} is not an unmodified Steam exe the map was made for")
    tmp_data = gd + "release/data_us.tmp"
    tmp_exes = [gd + name + ".tmp" for name in exes]
    temps = [tmp_data + "." + x for x in ("ni", "na", "nu")] + tmp_exes
    _remove(*temps)
    try:
        ys6_patch_data(gd + "release", tmp_data, m["data"])
        for name, tmp in zip(exes, tmp_exes):
            ys6_patch_exe(gd + name, tmp, m["exe"])
        install_with_backup([(gd + name, tmp) for name, tmp in zip(exes, tmp_exes)]
                            + [(gd + "release/data_us." + x, tmp_data + "." + x) for x in ("ni", "na", "nu")])
    finally:
        _remove(*temps)
    print("Ys VI is patched. Changed (originals kept as .backup):")
    print("  ys6_win.exe  ys6_win_dx9.exe  release/data_us.ni  release/data_us.na  release/data_us.nu")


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
    elif op == "ysf-patch" and len(a) == 1:
        cmd_ysf_patch(a[0])
    elif op == "ys6-patch" and len(a) == 1:
        cmd_ys6_patch(a[0])
    elif op == "yso-patch" and len(a) == 1:
        cmd_yso_patch(a[0])
    elif op == "xso2txt" and len(a) == 2:
        cmd_xso2txt(a[0], a[1])
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
