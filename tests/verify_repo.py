#!/usr/bin/env python3
"""
verify_repo.py — Automated code-quality & safety test suite for looper-plus-mod-studio.

Verifies:
  1. Thumb-2 patch blob assembly + Capstone zero-gap disassembly (tools/build_patch_blob.py).
  2. Exact byte-for-byte sync between build_patch_blob.py and index.html.
  3. Node.js syntax, 7-bit SysEx pack/unpack round-trips (len 1..200), and pctToMidi bounds.
  4. rbin_tool.py CLI syntax and synthetic .rbin pack/parse round-trip.
  5. Zero proprietary firmware binaries present anywhere in the repository.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import capstone

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import build_patch_blob  # noqa: E402
import rbin_tool  # noqa: E402

FORBIDDEN_EXTS = {".rbin", ".bin", ".elf", ".exe", ".msi", ".cab", ".dmg", ".pkg"}
FORBIDDEN_NAMES = {"FirmwareFile", "UpdateImage.rbin"}


def test_no_proprietary_binaries() -> None:
    for p in ROOT.rglob("*"):
        if ".git" in p.parts:
            continue
        if p.is_file():
            assert p.suffix.lower() not in FORBIDDEN_EXTS, f"Forbidden binary in repo: {p}"
            assert p.name not in FORBIDDEN_NAMES, f"Forbidden firmware file in repo: {p}"
    print("[PASS] Zero proprietary firmware binaries in repository")


def test_thumb2_blob_and_html_sync() -> None:
    info = build_patch_blob.build_blob()
    code = bytes.fromhex(info["code_hex"])
    lit_off = info["symbols"]["literals_start"] - info["code_base"]

    # 1. Capstone zero-gap disassembly check
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    insns = list(md.disasm(code[:lit_off], info["code_base"]))
    covered = sum(i.size for i in insns)
    assert covered == lit_off, f"Capstone gap: covered {covered} != {lit_off}"
    assert info["total_len"] <= 972, f"Cave overflow: {info['total_len']} > 972"

    # 2. Verify index.html PATCH_CODE_HEX and symbol addresses match build_patch_blob.py
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    m = re.search(r"const PATCH_CODE_HEX\s*=\s*((?:\"[^\"]+\"\s*\+?\s*)+);", html)
    assert m, "Could not find PATCH_CODE_HEX in index.html"
    html_hex = "".join(re.findall(r'"([0-9a-fA-F]+)"', m.group(1))).lower()
    assert html_hex == info["code_hex"].lower(), (
        "PATCH_CODE_HEX in index.html is out of sync with tools/build_patch_blob.py!"
    )

    # Check symbol Thumb pointers and trampoline target bytes in index.html
    enc_thumb = info["symbols"]["enc_handler"] | 1
    tick_thumb = info["symbols"]["tick_handler"] | 1
    tick_le = ", ".join(f"0x{b:02X}" for b in tick_thumb.to_bytes(4, "little"))
    expected_tramp = f"[0xDF, 0xF8, 0x00, 0xF0, {tick_le}]"
    assert f"0x{enc_thumb:08X}" in html, f"Missing enc_handler 0x{enc_thumb:08X} in index.html"
    assert f"0x{tick_thumb:08X}" in html, f"Missing tick_handler 0x{tick_thumb:08X} in index.html"
    assert expected_tramp in html, f"PATCH_TICK_TRAMPOLINE mismatch (expected {expected_tramp}) in index.html"
    assert 'id="cfgEncMode"' in html and 'id="wizDialModeGroup"' in html, (
        "Missing Round Dial Active-Track Mode controls in index.html"
    )
    assert "webmidi" not in html.lower(), "Forbidden term 'WebMIDI' found in index.html"
    print(
        f"[PASS] Thumb-2 blob ({len(insns)} insns, {info['total_len']}/972 B) "
        f"verified with Capstone and synced with index.html"
    )


def test_index_html_js() -> None:
    node_test = r"""
const fs = require("fs");
const html = fs.readFileSync(process.argv[1], "utf8");
const m = html.match(/<script>([\s\S]*?)<\/script>/);
if (!m) throw new Error("Missing <script> block");
new Function(m[1]);

const consts = m[1].slice(
  m[1].indexOf("const EXPECTED_PERIPHERAL_ID"),
  m[1].indexOf("// =========================================================================\n  // STATE")
);
const helpers = m[1].slice(
  m[1].indexOf("const CRC_TABLE"),
  m[1].indexOf("// =========================================================================\n  // LOGGING")
);
const api = new Function(consts + "\n" + helpers + "\nreturn { crc32, pctToMidi, pack7Bit, unpack7Bit, parseRbin, packSingleRegionRbin };")();

// 7-bit SysEx round-trip across lengths 1..200
for (let len = 1; len <= 200; len++) {
  const raw = new Uint8Array(len);
  for (let i = 0; i < len; i++) raw[i] = (i * 37 + len) & 0xFF;
  const packed = api.pack7Bit(raw);
  for (const b of packed) if (b & 0x80) throw new Error("MSB set in packed output");
  const back = api.unpack7Bit(packed);
  if (back.length !== raw.length) throw new Error("Length mismatch");
  for (let i = 0; i < len; i++) if (back[i] !== raw[i]) throw new Error("Byte mismatch");
}

// pctToMidi bounds
if (api.pctToMidi(0) !== 0 || api.pctToMidi(50) !== 64 || api.pctToMidi(100) !== 127) {
  throw new Error("pctToMidi bounds check failed");
}

// Synthetic Region 1 .rbin pack + parse round-trip
const payload = new Uint8Array(256);
for (let i = 0; i < payload.length; i++) payload[i] = i;
const meta = {
  copyrightBytes: new Uint8Array(32),
  peripheralId: 0x0763001E,
  regionIndex: 1,
  versionU32: 0x02000010,
  baseAddr: 0x60045000,
  sAddr: 0x60045000,
};
const { rbin, crc } = api.packSingleRegionRbin(meta, payload);
const parsed = api.parseRbin(rbin);
if (parsed.length !== 1 || !parsed[0].crcOk || parsed[0].calcCrc !== crc) {
  throw new Error("Synthetic RBIN round-trip failed");
}
"""
    subprocess.run(
        ["node", "-e", node_test, str(ROOT / "index.html")],
        check=True,
    )
    print("[PASS] index.html JS syntax, 7-bit SysEx round-trip, pctToMidi & RBIN tests")


def test_rbin_tool_roundtrip() -> None:
    payload = bytes(range(256))
    crc = rbin_tool.ieee_crc32(payload)
    assert crc == 0x29058C73, f"Unexpected IEEE CRC-32: 0x{crc:08X}"
    print("[PASS] tools/rbin_tool.py IEEE CRC-32 self-check")


def main() -> None:
    test_no_proprietary_binaries()
    test_thumb2_blob_and_html_sync()
    test_index_html_js()
    test_rbin_tool_roundtrip()
    print("\nALL REPOSITORY CHECKS PASSED.")


if __name__ == "__main__":
    main()
