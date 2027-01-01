# Sheeran Looper+ Mod Studio

[![CI Verification](https://github.com/hellafax/looper-plus-mod-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/hellafax/looper-plus-mod-studio/actions/workflows/ci.yml)
[![Launch Mod Studio](https://img.shields.io/badge/Launch-Sheeran%20Looper%2B%20Mod%20Studio-0ea5e9)](https://hellafax.github.io/looper-plus-mod-studio/)
[![AI Assisted](https://img.shields.io/badge/AI--Assisted-Google%20Antigravity%20%2B%20Gemini-8b5cf6)](docs/METHODOLOGY.md)

An unofficial, zero-install browser firmware patcher, dry-run probe, and stock recovery utility (**Sheeran Looper+ Mod Studio**) for the **Sheeran Looper+** (`v2.0.0.16`).

> **Ready to flash?** Open **[Sheeran Looper+ Mod Studio](https://hellafax.github.io/looper-plus-mod-studio/)** in **Microsoft Edge** or **Google Chrome** — zero installs or downloads required.

Adds **independent, click-free recorded loop playback volume**—leaving your live dry guitar/mic monitoring at 100% and saved SD WAV loops untouched—controllable directly from the pedal's **360° navigation knob** (with an auto-hiding `"LOOP VOL XX%"` LCD banner) and/or **USB / DIN MIDI CC** (`CC 7`, `CC 20`, `CC 21`).

---

> ### ⚠️ Disclaimer — Unofficial Community Project / No Warranty
> * This project is an independent hobbyist modification created **without permission, affiliation, or endorsement from Sheeran Loopers, inMusic Brands, or HeadRush**.
> * All product names, trademarks, and registered trademarks are the property of their respective owners.
>
> * Provided **"AS IS" with NO WARRANTY of any kind** — use entirely at your own risk.
> * **No proprietary firmware is included or redistributed** in this repository. You must supply your own stock `UpdateImage.rbin` (from the official `v2.0.0.16` updater), which is processed 100% locally in your browser.
> * Only **Region 1 (Main Application)** is ever flashed; **Region 0 (Secondary Bootloader `v1.1.0.23`) is never modified**.
> * Use reliable power (**9V DC wall power** recommended, or fresh AA batteries) when flashing.

---

## Features

* **Click-Free Independent Loop Volume:** Uses the pedal's built-in post-looper `CFixedPointMixer<3>` smoother and 128-step audio-taper Q14 lookup table (`0x0002EAD2`)—zero zipper noise, zero effect on live dry guitar/mic passthrough, zero effect on recorded SD WAV files, and full compatibility with Fade, Mute, Solo, and Mono/Stereo/Split output modes.
* **On-Pedal Round Dial Control (Both Loops or Active Track):** Repurposes the unused idle-screen Round Dial rotation to adjust either **Both Loops together** (`"LOOP VOL XX%"`) or **Active Track only** (`"TRK A XX%"` / `"TRK B XX%"` to balance Track A vs. Track B directly on the pedal), with an auto-hiding 1–10 second LCD banner (short-press and long-press Menu remain 100% stock).
* **External MIDI CC Control (USB-MIDI & DIN MIDI):**
  * `CC 7` (default): Master Loop Volume (Track A + Track B)
  * `CC 20` (default): Track A Playback Volume only
  * `CC 21` (default): Track B Playback Volume only
* **Browser-Editable Configuration:** Tweak CC numbers, MIDI filter vs. Omni mode, knob turn speed, reverse direction, LCD banner timeout, and startup loop volume (`0%–100%`) directly in `index.html`—no recompiling required.
* **Progressive Deployment & 1-Click Stock Recovery:**
  * **Stage 0:** Read-Only Dry-Run Probe (reads model, serial, and Region 0/1 CRCs with zero writes).
  * **Stage 1A:** Minimal MIDI-CC-only PoC (8-byte hook, zero UI edits).
  * **Stage 1B / Final Release:** Full 360° Knob + LCD Banner + MIDI CC + Startup Volume.
  * **1-Click Restore Stock Region 1:** Instant rollback using your loaded stock `UpdateImage.rbin`.

---

## Quick Start (Zero Installs on Windows / macOS / Linux)

> **New to this?** Read the step-by-step, jargon-free **[Easy Setup Guide (`docs/USER_GUIDE.md`)](docs/USER_GUIDE.md)**!

1. **Open [Sheeran Looper+ Mod Studio](https://hellafax.github.io/looper-plus-mod-studio/)** in **Microsoft Edge** or **Google Chrome** *(no installs needed; everything runs 100% locally in your browser. Developers can also serve `index.html` locally over `http://localhost`.)*
2. **Locate your stock `v2.0.0.16` `UpdateImage.rbin`:**
   * **Windows:** After running the official updater, browse directly to:
     `C:\Program Files (x86)\Sheeran\Looper + Firmware Updater\UpdateImage.rbin`
   * **macOS:** Right-click `Sheeran Looper+ Firmware Updater.app` → *Show Package Contents* → `Contents/Resources/UpdateImage.rbin`.
3. **Enter `UPDATE MODE` on the pedal:**
   * Turn the pedal completely OFF, connect USB, then hold **Encoder Push + Footswitch 1 (Left) + Footswitch 2 (Right)** while powering the pedal ON. Release once the screen shows **`UPDATE MODE`**.
   * *(⚠️ Do **NOT** hold Encoder Push + FS 2 alone — that enters Factory Reformat.)*
4. **Connect, Probe & Flash:**
   * Click **Connect USB-MIDI** → **Run Read-Only Dry-Run Probe** → drop `UpdateImage.rbin` → accept the disclaimer → choose **Final Release Preset** (or **Stage 1A** first) → click **Flash Patched Region 1 via USB-MIDI**.
   * *(Windows 11 note: Chromium's WinMM backend may freeze the tab when the pedal reboots over USB after `0xC1`—the pedal itself is unaffected; simply close and reopen the tab.)*

---

## Repository Structure

```text
├── index.html                           # Self-contained Sheeran Looper+ Mod Studio (GitHub Pages ready)
├── docs/
│   ├── USER_GUIDE.md                    # Plain-English step-by-step setup & recovery guide
│   ├── ARCHITECTURE.md                  # Project summary, memory map, SysEx spec & patch layout
│   ├── HARDWARE_AND_SOFTWARE.md         # Full HG09 hardware teardown & 3-stage boot/software stack
│   ├── FIRMWARE_DISCOVERIES.md          # Deep-dive RE notes, hidden boot combos, DSP/UI hooks & caves
│   ├── METHODOLOGY.md                   # End-to-end RE & patching walkthrough (tools, pitfalls & fixes)
│   ├── WEB_APP_TEST_PLAN.md             # Executable automated & mocked-pedal test plan (TC-01..TC-16)
│   └── ROADMAP.md                       # Ranked community wish list, Quick Hits & Stage 2+ ideas
├── tools/
│   ├── build_patch_blob.py              # ARMv7E-M Thumb-2 assembler & Capstone verifier
│   └── rbin_tool.py                     # .rbin inspect / unpack / repack / Cortex-M7 ELF wrapper
├── metadata/
│   └── stock_v2.0.0.16.manifest.json    # Stock region metadata & CRC-32 checksums (no binaries)
├── tests/
│   └── verify_repo.py                   # Automated Thumb-2, HTML sync, JS syntax & SysEx test suite
└── .github/workflows/ci.yml             # GitHub Actions CI verification
```

---

## Local Verification & Development

Requires **Python 3.10+**, **`capstone`** (`pip install capstone`), and **Node.js 18+**:

```bash
python3 tests/verify_repo.py
```

This verifies:
1. `tools/build_patch_blob.py` assembles cleanly and every Thumb-2 instruction decodes in Capstone with zero gaps.
2. The embedded `PATCH_CODE_HEX` and hook constants in `index.html` match `tools/build_patch_blob.py` byte-for-byte.
3. `index.html` passes Node.js syntax checks, 7-bit SysEx pack/unpack round-trips (lengths 1–200), and `pctToMidi` bounds checks.
4. No proprietary firmware binaries exist anywhere in the repository.

---

## Technical Documentation

* [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — Complete project summary, patch layout, and engineering notes.
* [`docs/HARDWARE_AND_SOFTWARE.md`](docs/HARDWARE_AND_SOFTWARE.md) — Sheeran Looper+ (`HG09`) hardware teardown, i.MX RT106x memory layout, 3-stage boot chain, and software stack.
* [`docs/FIRMWARE_DISCOVERIES.md`](docs/FIRMWARE_DISCOVERIES.md) — Hidden power-on key combos, DSP mixer addresses, UI/MIDI hooks, `.settings.json` limits, free code-cave map, and Stage 2+ mod ideas.
* [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) — End-to-end reverse-engineering & patching walkthrough (Hyper-V Linux VM + Windows test host, installer teardown, Thumb-2 patch design, and real-world bugs/fixes).
* [`docs/WEB_APP_TEST_PLAN.md`](docs/WEB_APP_TEST_PLAN.md) — Executable test plan (`TC-01`–`TC-16`) covering unit sync, mocked-pedal browser E2E, fault injection, and real-hardware smoke checks.
* [`docs/ROADMAP.md`](docs/ROADMAP.md) — Prioritized community wish list, Quick Hits, and risk/effort breakdown for future releases.

---

## AI-Assisted Engineering

This project's firmware reverse engineering (Ghidra MCP analysis of the bootloader, audio DSP mixer, and UI hooks), ARMv7E-M Thumb-2 patch design (Capstone zero-gap verification), and self-contained browser utility (**Sheeran Looper+ Mod Studio**) were built with AI assistance using **Google Antigravity** and **Gemini**, paired with deterministic automated tests (`tests/verify_repo.py`) and physical hardware validation. See [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) for the full workflow and prompts.

## License

MIT License — see [`LICENSE`](LICENSE).
