#!/usr/bin/env python3
"""
rbin_tool.py — Unpack, inspect, repack, and ELF-wrap inMusic/Rane `.rbin` firmware containers
(e.g., Sheeran Looper+ UpdateImage.rbin / FirmwareFile).

All operations are non-destructive and never modify original files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path
from typing import Any

RBIN_MAGIC = b"!Rbn"
RBIN_HEADER_FMT = "<4s32sIIIIIIII"
RBIN_HEADER_SIZE = struct.calcsize(RBIN_HEADER_FMT)  # 0x44 (68 bytes)
RBIN_SECTION_FMT = "<IIII"
RBIN_SECTION_SIZE = struct.calcsize(RBIN_SECTION_FMT)  # 0x10 (16 bytes)

REGION_DEFAULT_NAMES = {
    0: "bootloader",
    1: "app",
}

# Standard ARM Cortex-M core exception names (indices 1..15)
CORE_EXCEPTION_NAMES = {
    1: "Reset_Handler",
    2: "NMI_Handler",
    3: "HardFault_Handler",
    4: "MemManage_Handler",
    5: "BusFault_Handler",
    6: "UsageFault_Handler",
    11: "SVC_Handler",
    12: "DebugMon_Handler",
    14: "PendSV_Handler",
    15: "SysTick_Handler",
}


def ieee_crc32(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF


def parse_rbin(data: bytes) -> list[dict[str, Any]]:
    regions: list[dict[str, Any]] = []
    off = 0
    total_len = len(data)

    while off < total_len:
        if off + RBIN_HEADER_SIZE > total_len:
            raise ValueError(f"Truncated region header at offset 0x{off:X}")

        (
            magic,
            copyright_raw,
            peripheral_id,
            region_index,
            version_u32,
            base_addr,
            data_size,
            region_crc,
            total_chunk_size,
            num_sections,
        ) = struct.unpack_from(RBIN_HEADER_FMT, data, off)

        if magic != RBIN_MAGIC:
            raise ValueError(
                f"Invalid magic at offset 0x{off:X}: expected {RBIN_MAGIC!r}, got {magic!r}"
            )
        if total_chunk_size < RBIN_HEADER_SIZE or off + total_chunk_size > total_len:
            raise ValueError(
                f"Invalid total_chunk_size 0x{total_chunk_size:X} at offset 0x{off:X}"
            )

        v_build, v_patch, v_minor, v_major = struct.unpack("<BBBB", struct.pack("<I", version_u32))

        sections: list[dict[str, Any]] = []
        sec_table_off = off + RBIN_HEADER_SIZE
        for s_idx in range(num_sections):
            desc_off = sec_table_off + s_idx * RBIN_SECTION_SIZE
            if desc_off + RBIN_SECTION_SIZE > off + total_chunk_size:
                raise ValueError(f"Section {s_idx} descriptor out of bounds in region {region_index}")
            s_addr, s_len, s_crc, s_rel_off = struct.unpack_from(RBIN_SECTION_FMT, data, desc_off)
            abs_start = off + s_rel_off
            abs_end = abs_start + s_len
            if abs_end > off + total_chunk_size:
                raise ValueError(
                    f"Section {s_idx} payload out of bounds in region {region_index}: "
                    f"0x{abs_start:X}..0x{abs_end:X}"
                )
            payload = data[abs_start:abs_end]
            calc_crc = ieee_crc32(payload)
            sections.append(
                {
                    "index": s_idx,
                    "target_addr": s_addr,
                    "length": s_len,
                    "crc32": s_crc,
                    "computed_crc32": calc_crc,
                    "crc_ok": calc_crc == s_crc,
                    "data_offset": s_rel_off,
                    "file_offset": abs_start,
                    "payload": payload,
                }
            )

        regions.append(
            {
                "file_offset": off,
                "magic": magic.decode("ascii"),
                "copyright": copyright_raw.rstrip(b"\x00").decode("ascii", "replace"),
                "copyright_hex": copyright_raw.hex(),
                "peripheral_id": peripheral_id,
                "region_index": region_index,
                "version_u32": version_u32,
                "version_str": f"{v_major}.{v_minor}.{v_patch}.{v_build}",
                "base_addr": base_addr,
                "data_size": data_size,
                "region_crc32": region_crc,
                "total_chunk_size": total_chunk_size,
                "num_sections": num_sections,
                "sections": sections,
            }
        )
        off += total_chunk_size

    return regions


def cmd_inspect(args: argparse.Namespace) -> int:
    src = Path(args.input)
    data = src.read_bytes()
    regions = parse_rbin(data)

    print(f"File: {src} ({len(data)} bytes / 0x{len(data):X})")
    print(f"SHA-256: {hashlib.sha256(data).hexdigest()}")
    print(f"Regions: {len(regions)}")

    all_ok = True
    for r in regions:
        print(
            f"\nRegion {r['region_index']} @ 0x{r['file_offset']:X} "
            f"(chunk 0x{r['total_chunk_size']:X} bytes):"
        )
        print(f"  Copyright:     {r['copyright']!r}")
        print(f"  PeripheralID:  0x{r['peripheral_id']:08X}")
        print(f"  Version:       v{r['version_str']} (0x{r['version_u32']:08X})")
        print(f"  BaseAddr:      0x{r['base_addr']:08X}")
        print(f"  DataSize:      0x{r['data_size']:08X} ({r['data_size']} bytes)")
        print(f"  RegionCRC32:   0x{r['region_crc32']:08X}")
        print(f"  NumSections:   {r['num_sections']}")
        for s in r["sections"]:
            ok = "OK" if s["crc_ok"] else "MISMATCH"
            if not s["crc_ok"]:
                all_ok = False
            print(
                f"  Section[{s['index']}]: target=0x{s['target_addr']:08X}, "
                f"len=0x{s['length']:X} ({s['length']} B), "
                f"file_off=0x{s['file_offset']:X}, "
                f"crc=0x{s['crc32']:08X} [{ok}]"
            )
            if len(s["payload"]) >= 8:
                sp, reset = struct.unpack_from("<II", s["payload"], 0)
                print(f"    VectorTable: SP=0x{sp:08X}, Reset_Handler=0x{reset:08X}")

    return 0 if all_ok else 1


def cmd_unpack(args: argparse.Namespace) -> int:
    src = Path(args.input)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    data = src.read_bytes()
    regions = parse_rbin(data)

    manifest_regions: list[dict[str, Any]] = []
    for r in regions:
        r_idx = r["region_index"]
        base_name = REGION_DEFAULT_NAMES.get(r_idx, f"region_{r_idx}")
        sec_entries: list[dict[str, Any]] = []

        for s in r["sections"]:
            if len(r["sections"]) == 1:
                fname = f"{base_name}.bin"
            else:
                fname = f"{base_name}_sec{s['index']}.bin"
            out_path = out_dir / fname
            out_path.write_bytes(s["payload"])

            if not s["crc_ok"]:
                raise ValueError(
                    f"CRC mismatch while unpacking region {r_idx} sec {s['index']}: "
                    f"header=0x{s['crc32']:08X}, computed=0x{s['computed_crc32']:08X}"
                )

            sec_entries.append(
                {
                    "index": s["index"],
                    "file": fname,
                    "target_addr": f"0x{s['target_addr']:08X}",
                    "data_offset": f"0x{s['data_offset']:X}",
                    "length": s["length"],
                    "crc32": f"0x{s['crc32']:08X}",
                }
            )
            print(f"Wrote {out_path} ({s['length']} bytes, CRC32=0x{s['crc32']:08X})")

        manifest_regions.append(
            {
                "region_index": r_idx,
                "name": base_name,
                "copyright": r["copyright"],
                "copyright_hex": r["copyright_hex"],
                "peripheral_id": f"0x{r['peripheral_id']:08X}",
                "version_u32": f"0x{r['version_u32']:08X}",
                "version_str": r["version_str"],
                "base_addr": f"0x{r['base_addr']:08X}",
                "sections": sec_entries,
            }
        )

    manifest = {
        "source_file": str(src.resolve()),
        "source_size": len(data),
        "source_sha256": hashlib.sha256(data).hexdigest(),
        "regions": manifest_regions,
    }
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {manifest_path}")
    return 0


def cmd_pack(args: argparse.Namespace) -> int:
    manifest_path = Path(args.manifest)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    base_dir = manifest_path.parent

    selected: set[int] | None = None
    if args.regions:
        selected = {int(x.strip()) for x in args.regions.split(",") if x.strip()}

    out_chunks: list[bytes] = []
    for r in manifest["regions"]:
        r_idx = int(r["region_index"])
        if selected is not None and r_idx not in selected:
            continue

        if "copyright_hex" in r:
            copyright_bytes = bytes.fromhex(r["copyright_hex"])
            if len(copyright_bytes) != 32:
                raise ValueError(f"Region {r_idx} copyright_hex must be 32 bytes")
        else:
            cb = r["copyright"].encode("ascii")
            if len(cb) > 32:
                raise ValueError(f"Region {r_idx} copyright exceeds 32 bytes")
            copyright_bytes = cb.ljust(32, b"\x00")

        peripheral_id = int(r["peripheral_id"], 0)
        version_u32 = int(r["version_u32"], 0)
        base_addr = int(r["base_addr"], 0)

        sections = r["sections"]
        num_sections = len(sections)
        header_and_table_size = RBIN_HEADER_SIZE + num_sections * RBIN_SECTION_SIZE

        sec_descs: list[bytes] = []
        sec_payloads: list[bytes] = []
        cur_rel_off = header_and_table_size
        total_data_size = 0
        all_payload_concat = bytearray()

        for s in sections:
            sec_path = base_dir / s["file"]
            payload = sec_path.read_bytes()
            s_crc = ieee_crc32(payload)
            s_addr = int(s["target_addr"], 0)

            sec_descs.append(struct.pack(RBIN_SECTION_FMT, s_addr, len(payload), s_crc, cur_rel_off))
            sec_payloads.append(payload)
            all_payload_concat.extend(payload)
            cur_rel_off += len(payload)
            total_data_size += len(payload)

        region_crc = ieee_crc32(bytes(all_payload_concat))
        total_chunk_size = cur_rel_off

        hdr = struct.pack(
            RBIN_HEADER_FMT,
            RBIN_MAGIC,
            copyright_bytes,
            peripheral_id,
            r_idx,
            version_u32,
            base_addr,
            total_data_size,
            region_crc,
            total_chunk_size,
            num_sections,
        )
        out_chunks.append(hdr + b"".join(sec_descs) + b"".join(sec_payloads))
        print(
            f"Packed Region {r_idx} ({r.get('name', '')}): "
            f"{total_data_size} B payload, {total_chunk_size} B chunk, CRC32=0x{region_crc:08X}"
        )

    out_bytes = b"".join(out_chunks)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(out_bytes)
    print(f"Wrote {out_path} ({len(out_bytes)} bytes, SHA-256={hashlib.sha256(out_bytes).hexdigest()})")
    return 0


def _uleb128(val: int) -> bytes:
    out = bytearray()
    while True:
        byte = val & 0x7F
        val >>= 7
        if val:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            break
    return bytes(out)


def _build_arm_attributes_cortex_m7() -> bytes:
    """
    Build a minimal EABI `.ARM.attributes` section tagging ARMv7E-M (Cortex-M7,
    Thumb-2, M-profile) so Ghidra's ELF loader selects `ARM:LE:32:Cortex`.
    """
    # File-level attributes sub-subsection (Tag_File = 1)
    attrs = bytearray()
    # Tag_CPU_name (5): NTBS "Cortex-M7\0"
    attrs += _uleb128(5) + b"Cortex-M7\x00"
    # Tag_CPU_arch (6): 13 = ARMv7E-M
    attrs += _uleb128(6) + _uleb128(13)
    # Tag_CPU_arch_profile (7): 'M' (0x4D) = Microcontroller profile
    attrs += _uleb128(7) + _uleb128(ord("M"))
    # Tag_ARM_ISA_use (8): 0 = No ARM ISA
    attrs += _uleb128(8) + _uleb128(0)
    # Tag_THUMB_ISA_use (9): 2 = Thumb-2
    attrs += _uleb128(9) + _uleb128(2)
    # Tag_FP_arch (10): 7 = FPv5/FP-D16 for ARMv8 (or 6 = FPv4-SP; 7 covers Cortex-M7 DP)
    attrs += _uleb128(10) + _uleb128(7)

    file_subsec = bytes([1]) + struct.pack("<I", 5 + len(attrs)) + bytes(attrs)
    vendor = b"aeabi\x00"
    vendor_subsec = struct.pack("<I", 4 + len(vendor) + len(file_subsec)) + vendor + file_subsec
    return b"A" + vendor_subsec


def _arm_decompress1(src_bytes: bytes, out_len: int) -> tuple[bytes, int]:
    """Replicate ARM Compiler `__decompress1` (LZ77/zero-run scatter-load handler)."""
    out = bytearray()
    i = 0
    while len(out) < out_len:
        ctrl = src_bytes[i]
        i += 1
        lit_len = ctrl & 7
        if lit_len == 0:
            lit_len = src_bytes[i]
            i += 1
        run_len = ctrl >> 4
        if run_len == 0:
            run_len = src_bytes[i]
            i += 1
        for _ in range(lit_len - 1):
            out.append(src_bytes[i])
            i += 1
        if ctrl & 8:
            dist = src_bytes[i]
            i += 1
            for _ in range(run_len + 2):
                out.append(out[-dist])
        else:
            out.extend(b"\x00" * run_len)
    if len(out) != out_len:
        raise ValueError(f"__decompress1 length mismatch: got {len(out)}, expected {out_len}")
    return bytes(out), i


def _parse_arm_scatter_regions(
    bin_data: bytes, base_addr: int, table_addr: int, num_entries: int
) -> list[tuple[int, int, bytes, str]]:
    """
    Simulate an ARM scatter-load table at `table_addr` (`num_entries` × 16-byte entries).
    Returns a list of `(dst_vaddr, memsz, init_bytes, kind)` where `init_bytes` is empty
    for zeroinit (BSS) entries.
    """
    results: list[tuple[int, int, bytes, str]] = []
    tbl_off = table_addr - base_addr
    for idx in range(num_entries):
        src, dst, sz, raw_fn = struct.unpack_from("<4I", bin_data, tbl_off + idx * 16)
        fn = ((table_addr - 1) - raw_fn) if (raw_fn & 1) else raw_fn
        # Identify handler by first instruction of the ARM helper:
        #   __scatterload_zeroinit starts with `movs r3, #0` (0x2300)
        #   __scatterload_copy     starts with `subs r2, #0x10` (0x3a10)
        #   __decompress1          starts with `add r2, r1` (0x440a)
        first_hw = struct.unpack_from("<H", bin_data, (fn & ~1) - base_addr)[0]
        if first_hw == 0x3A10:  # copy
            soff = src - base_addr
            payload = bin_data[soff : soff + sz]
            results.append((dst, sz, payload, "copy"))
        elif first_hw == 0x440A:  # __decompress1
            soff = src - base_addr
            payload, consumed = _arm_decompress1(bin_data[soff:], sz)
            results.append((dst, sz, payload, f"rle({consumed}B->{sz}B)"))
        elif first_hw == 0x2300:  # zeroinit
            results.append((dst, sz, b"", "zeroinit"))
        else:
            raise ValueError(
                f"Unknown scatter handler 0x{fn:08X} (first hw 0x{first_hw:04X}) at entry {idx}"
            )
    return results


def wrap_cortex_m_elf(
    bin_data: bytes,
    base_addr: int,
    include_imxrt106x_ram: bool = True,
    vector_count: int = 255,
    scatter_table: tuple[int, int] | None = None,
) -> bytes:
    """
    Wrap a raw Cortex-M flash binary into a 32-bit little-endian ARM ELF (`ET_EXEC`)
    with:
      - `PT_LOAD` segment for flash (`base_addr`)
      - Optional ARM scatter-loaded RAM segments (ITCM/DTCM/OCRAM pre-populated as
        PROGBITS so Ghidra auto-analyzes RAM-resident code, RTTI, and data!)
      - Fallback uninitialized i.MX RT106x RAM segments when `scatter_table` is None
      - `.ARM.attributes` section tagging ARMv7E-M / Cortex-M7
      - `.symtab` / `.strtab` containing `g_pfnVectors` and Thumb vector handlers
    """
    if len(bin_data) < 8:
        raise ValueError("Binary too small to contain Cortex-M vector table")

    initial_sp, reset_handler = struct.unpack_from("<II", bin_data, 0)

    # ELF32 constants
    EI_CLASS_32 = 1
    EI_DATA_LSB = 1
    EV_CURRENT = 1
    ET_EXEC = 2
    EM_ARM = 40
    EF_ARM_EABI_VER5 = 0x05000000

    PT_LOAD = 1
    PF_X, PF_W, PF_R = 1, 2, 4

    SHT_NULL = 0
    SHT_PROGBITS = 1
    SHT_SYMTAB = 2
    SHT_STRTAB = 3
    SHT_NOBITS = 8
    SHT_ARM_ATTRIBUTES = 0x70000003

    SHF_WRITE = 0x1
    SHF_ALLOC = 0x2
    SHF_EXECINSTR = 0x4

    STB_LOCAL = 0
    STB_GLOBAL = 1
    STT_OBJECT = 1
    STT_FUNC = 2

    # Build program headers list:
    # Each entry: (vaddr, memsz, filesz, flags, sec_name, sec_type, sec_flags, payload)
    segments: list[tuple[int, int, int, int, str, int, int, bytes]] = [
        (
            base_addr,
            len(bin_data),
            len(bin_data),
            PF_R | PF_X,
            ".flash",
            SHT_PROGBITS,
            SHF_ALLOC | SHF_EXECINSTR,
            bin_data,
        ),
    ]
    if scatter_table is not None:
        tbl_addr, tbl_count = scatter_table
        sc_regions = _parse_arm_scatter_regions(bin_data, base_addr, tbl_addr, tbl_count)
        for idx, (dst, memsz, payload, kind) in enumerate(sc_regions):
            if 0x00000000 <= dst < 0x00040000:
                sname = ".itcm"
                pflags = PF_R | PF_W | PF_X
                sflags = SHF_ALLOC | SHF_WRITE | SHF_EXECINSTR
            elif 0x20000000 <= dst < 0x20040000:
                sname = ".dtcm_data" if payload else ".dtcm_bss"
                pflags = PF_R | PF_W
                sflags = SHF_ALLOC | SHF_WRITE
            elif 0x20200000 <= dst < 0x20280000:
                sname = f".ocram_{idx}" if payload else ".ocram_bss"
                pflags = PF_R | PF_W | PF_X if dst == 0x20200000 else PF_R | PF_W
                sflags = SHF_ALLOC | SHF_WRITE | (SHF_EXECINSTR if dst == 0x20200000 else 0)
            else:
                sname = f".ram_{idx}"
                pflags = PF_R | PF_W
                sflags = SHF_ALLOC | SHF_WRITE
            stype = SHT_PROGBITS if payload else SHT_NOBITS
            segments.append((dst, memsz, len(payload), pflags, sname, stype, sflags, payload))
            print(f"  Scatter[{idx}] {kind:18s}: 0x{dst:08X}..0x{dst+memsz:08X} ({memsz} B) -> {sname}")
    elif include_imxrt106x_ram:
        segments.extend(
            [
                (
                    0x00000000,
                    0x40000,
                    0,
                    PF_R | PF_W | PF_X,
                    ".itcm",
                    SHT_NOBITS,
                    SHF_ALLOC | SHF_WRITE | SHF_EXECINSTR,
                    b"",
                ),
                (
                    0x20000000,
                    0x40000,
                    0,
                    PF_R | PF_W,
                    ".dtcm",
                    SHT_NOBITS,
                    SHF_ALLOC | SHF_WRITE,
                    b"",
                ),
                (
                    0x20200000,
                    0x80000,
                    0,
                    PF_R | PF_W | PF_X,
                    ".ocram",
                    SHT_NOBITS,
                    SHF_ALLOC | SHF_WRITE | SHF_EXECINSTR,
                    b"",
                ),
            ]
        )

    # Build string tables and symbol table
    strtab = bytearray(b"\x00")

    def add_str(buf: bytearray, s: str) -> int:
        pos = len(buf)
        buf.extend(s.encode("ascii") + b"\x00")
        return pos

    flash_shndx = 1

    def section_for_addr(addr: int) -> int:
        a = addr & ~1
        for i, seg in enumerate(segments, start=1):
            if seg[0] <= a < seg[0] + seg[1]:
                return i
        return 0

    # Collect unique symbols from vector table
    local_syms: list[tuple[int, int, int, int, int, int]] = [
        (0, 0, 0, 0, 0, 0),  # STN_UNDEF
    ]
    global_syms: list[tuple[int, int, int, int, int, int]] = []

    # g_pfnVectors object symbol at base_addr
    vt_bytes = min(vector_count * 4, len(bin_data))
    global_syms.append(
        (
            add_str(strtab, "g_pfnVectors"),
            base_addr,
            vt_bytes,
            (STB_GLOBAL << 4) | STT_OBJECT,
            0,
            flash_shndx,
        )
    )

    seen_handlers: dict[int, str] = {}
    max_vecs = min(vector_count, len(bin_data) // 4)
    for idx in range(1, max_vecs):
        vec = struct.unpack_from("<I", bin_data, idx * 4)[0]
        if vec == 0 or (vec & 1) == 0:
            continue
        shndx = section_for_addr(vec)
        if shndx == 0:
            continue
        if vec in seen_handlers:
            continue
        if idx in CORE_EXCEPTION_NAMES:
            name = CORE_EXCEPTION_NAMES[idx]
        else:
            name = f"IRQ_{idx - 16}_Handler"
        seen_handlers[vec] = name
        global_syms.append(
            (
                add_str(strtab, name),
                vec,  # Keep Thumb bit (LSB=1) per ARM ELF spec!
                0,
                (STB_GLOBAL << 4) | STT_FUNC,
                0,
                shndx,
            )
        )

    symtab_bytes = bytearray()
    for sym in local_syms + global_syms:
        symtab_bytes.extend(struct.pack("<IIIBBH", *sym))
    first_global_idx = len(local_syms)

    arm_attrs_bytes = _build_arm_attributes_cortex_m7()

    # Build .shstrtab
    shstrtab = bytearray(b"\x00")
    seg_name_offs = [add_str(shstrtab, seg[4]) for seg in segments]
    attrs_name_off = add_str(shstrtab, ".ARM.attributes")
    symtab_name_off = add_str(shstrtab, ".symtab")
    strtab_name_off = add_str(shstrtab, ".strtab")
    shstrtab_name_off = add_str(shstrtab, ".shstrtab")

    ehdr_size = 52
    phdr_size = 32
    shdr_size = 40
    num_phdrs = len(segments)

    # Layout file offsets
    phoff = ehdr_size
    cur_off = phoff + num_phdrs * phdr_size
    # Align flash payload to 0x1000 for cleanliness
    cur_off = (cur_off + 0xFFF) & ~0xFFF

    seg_file_offs: list[int] = []
    body = bytearray(cur_off - (phoff + num_phdrs * phdr_size))
    for seg in segments:
        filesz = seg[2]
        payload = seg[7]
        if filesz > 0:
            seg_file_offs.append(cur_off)
            body.extend(payload)
            cur_off += filesz
        else:
            seg_file_offs.append(0)

    def append_blob(blob: bytes, align: int = 4) -> int:
        nonlocal cur_off
        pad = (-cur_off) % align
        if pad:
            body.extend(b"\x00" * pad)
            cur_off += pad
        off = cur_off
        body.extend(blob)
        cur_off += len(blob)
        return off

    attrs_off = append_blob(arm_attrs_bytes, 4)
    symtab_off = append_blob(bytes(symtab_bytes), 4)
    strtab_off = append_blob(bytes(strtab), 1)
    shstrtab_off = append_blob(bytes(shstrtab), 1)

    pad = (-cur_off) % 4
    if pad:
        body.extend(b"\x00" * pad)
        cur_off += pad
    shoff = cur_off

    # Build program headers
    phdrs = bytearray()
    for seg, foff in zip(segments, seg_file_offs):
        vaddr, memsz, filesz, flags = seg[0], seg[1], seg[2], seg[3]
        phdrs.extend(
            struct.pack(
                "<IIIIIIII",
                PT_LOAD,
                foff,
                vaddr,
                vaddr,
                filesz,
                memsz,
                flags,
                0x1000,
            )
        )

    # Section indices
    idx_attrs = 1 + len(segments)
    idx_symtab = idx_attrs + 1
    idx_strtab = idx_symtab + 1
    idx_shstrtab = idx_strtab + 1
    num_shdrs = idx_shstrtab + 1

    # Build section headers
    shdrs = bytearray()
    # [0] SHT_NULL
    shdrs.extend(struct.pack("<IIIIIIIIII", 0, SHT_NULL, 0, 0, 0, 0, 0, 0, 0, 0))
    # [1..N] loadable segments
    for seg, name_off, foff in zip(segments, seg_name_offs, seg_file_offs):
        vaddr, memsz, filesz, _, _, stype, sflags, _ = seg
        shdrs.extend(
            struct.pack(
                "<IIIIIIIIII",
                name_off,
                stype,
                sflags,
                vaddr,
                foff,
                memsz if stype == SHT_NOBITS else filesz,
                0,
                0,
                4,
                0,
            )
        )
    # .ARM.attributes
    shdrs.extend(
        struct.pack(
            "<IIIIIIIIII",
            attrs_name_off,
            SHT_ARM_ATTRIBUTES,
            0,
            0,
            attrs_off,
            len(arm_attrs_bytes),
            0,
            0,
            1,
            0,
        )
    )
    # .symtab
    shdrs.extend(
        struct.pack(
            "<IIIIIIIIII",
            symtab_name_off,
            SHT_SYMTAB,
            0,
            0,
            symtab_off,
            len(symtab_bytes),
            idx_strtab,
            first_global_idx,
            4,
            16,
        )
    )
    # .strtab
    shdrs.extend(
        struct.pack(
            "<IIIIIIIIII",
            strtab_name_off,
            SHT_STRTAB,
            0,
            0,
            strtab_off,
            len(strtab),
            0,
            0,
            1,
            0,
        )
    )
    # .shstrtab
    shdrs.extend(
        struct.pack(
            "<IIIIIIIIII",
            shstrtab_name_off,
            SHT_STRTAB,
            0,
            0,
            shstrtab_off,
            len(shstrtab),
            0,
            0,
            1,
            0,
        )
    )

    e_ident = (
        b"\x7fELF"
        + bytes([EI_CLASS_32, EI_DATA_LSB, EV_CURRENT, 0, 0])
        + b"\x00" * 7
    )
    ehdr = struct.pack(
        "<16sHHIIIIIHHHHHH",
        e_ident,
        ET_EXEC,
        EM_ARM,
        EV_CURRENT,
        reset_handler,
        phoff,
        shoff,
        EF_ARM_EABI_VER5,
        ehdr_size,
        phdr_size,
        num_phdrs,
        shdr_size,
        num_shdrs,
        idx_shstrtab,
    )

    return ehdr + bytes(phdrs) + bytes(body) + bytes(shdrs)


def cmd_wrap_elf(args: argparse.Namespace) -> int:
    src = Path(args.input)
    out = Path(args.output)
    base_addr = int(args.base, 0)
    bin_data = src.read_bytes()
    scatter_table = None
    if args.scatter_table:
        addr_s, cnt_s = args.scatter_table.split(":")
        scatter_table = (int(addr_s, 0), int(cnt_s, 0))
    elf_bytes = wrap_cortex_m_elf(
        bin_data,
        base_addr=base_addr,
        include_imxrt106x_ram=not args.no_ram,
        scatter_table=scatter_table,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(elf_bytes)
    sp, reset = struct.unpack_from("<II", bin_data, 0)
    print(
        f"Wrapped {src} -> {out} ({len(elf_bytes)} bytes, base=0x{base_addr:08X}, "
        f"SP=0x{sp:08X}, entry=0x{reset:08X})"
    )
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    a = Path(args.file_a).read_bytes()
    b = Path(args.file_b).read_bytes()
    ha = hashlib.sha256(a).hexdigest()
    hb = hashlib.sha256(b).hexdigest()
    print(f"A: {args.file_a} ({len(a)} bytes, SHA-256={ha})")
    print(f"B: {args.file_b} ({len(b)} bytes, SHA-256={hb})")
    if a == b:
        print("MATCH: Files are byte-for-byte identical.")
        return 0
    print("MISMATCH: Files differ!")
    for i, (xa, xb) in enumerate(zip(a, b)):
        if xa != xb:
            print(f"  First difference at offset 0x{i:X}: 0x{xa:02X} != 0x{xb:02X}")
            break
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="inMusic/Rane .rbin firmware container tool")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ins = sub.add_parser("inspect", help="Inspect and verify .rbin headers and CRCs")
    p_ins.add_argument("input", help="Path to .rbin file")
    p_ins.set_defaults(func=cmd_inspect)

    p_unp = sub.add_parser("unpack", help="Unpack .rbin regions and write manifest.json")
    p_unp.add_argument("input", help="Path to .rbin file")
    p_unp.add_argument("out_dir", help="Output directory")
    p_unp.set_defaults(func=cmd_unpack)

    p_pck = sub.add_parser("pack", help="Repack .rbin from manifest.json and region binaries")
    p_pck.add_argument("manifest", help="Path to manifest.json")
    p_pck.add_argument("output", help="Output .rbin path")
    p_pck.add_argument(
        "--regions",
        help="Optional comma-separated list of region indices to include (e.g. '1')",
    )
    p_pck.set_defaults(func=cmd_pack)

    p_elf = sub.add_parser("wrap-elf", help="Wrap raw Cortex-M binary into an ARM ELF for Ghidra")
    p_elf.add_argument("input", help="Input raw .bin file")
    p_elf.add_argument("output", help="Output .elf file")
    p_elf.add_argument("--base", required=True, help="Linked flash base address (e.g. 0x6000A000)")
    p_elf.add_argument("--no-ram", action="store_true", help="Omit i.MX RT106x ITCM/DTCM/OCRAM blocks")
    p_elf.add_argument(
        "--scatter-table",
        help="Optional ARM scatter-load table as ADDR:COUNT (e.g. 0x60086CE8:6) to pre-populate RAM",
    )
    p_elf.set_defaults(func=cmd_wrap_elf)

    p_ver = sub.add_parser("verify", help="Verify two files are byte-for-byte identical")
    p_ver.add_argument("file_a")
    p_ver.add_argument("file_b")
    p_ver.set_defaults(func=cmd_verify)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
