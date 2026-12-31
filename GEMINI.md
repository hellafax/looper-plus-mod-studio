---
description: Project invariants, UX terminology, and verification gates for Sheeran Looper+ Mod Studio.
---

# Sheeran Looper+ Mod Studio — Workspace Rules

## 1. Strict Binary & Privacy Hygiene
- **Never commit proprietary vendor binaries** (`*.rbin`, `*.bin`, `*.elf`, `*.exe`, `*.msi`, `FirmwareFile`, `UpdateImage*`, or `ghidra_*` projects).
- Never include personal usernames, hostnames, or local machine filesystem paths in committed metadata or docs (use generic placeholders like `<work-dir>`).

## 2. Branding & Layman-First UX Invariants
- Always refer to the web app as **Sheeran Looper+ Mod Studio** — never use the term `WebMIDI` in user-facing UI, titles, badges, logs, or docs.
- Use **one consistent set of physical control names** everywhere across Simple Wizard, Advanced Studio, logs, and docs:
  - **`Round Dial`** (not `Enc Push`, `Encoder Push`, or `360° knob`)
  - **`Left Footswitch`** (not `FS1` or `Left FS`)
  - **`Right Footswitch`** (not `FS2` or `Right FS`)
- Put **9V wall power** first in all hardware power-on / recovery checklists, and match the numbered checklist + visual pill flow across Simple Wizard, Advanced Studio, and `docs/USER_GUIDE.md`.
- Keep Simple Wizard Mode free of internal firmware jargon (`Region 1`, `Region 0`, `Secondary Bootloader`, `RELEASE`); keep technical hex/CRC details inside Advanced Studio's collapsible drawer.

## 3. Mandatory Verification Gate
- Whenever `index.html` is modified, increment the visible version badge (`#appVersionBadge`, e.g. `v2.1.1` → `v2.1.2`) so users can immediately confirm when GitHub Pages has deployed the update.
- After any change to `index.html` or `tools/build_patch_blob.py`, run `python3 tests/verify_repo.py` and confirm all checks pass (Capstone zero-gap disassembly, byte-for-byte `PATCH_CODE_HEX` sync, JS syntax, 7-bit SysEx round-trip, and zero proprietary binaries) before committing or publishing.
