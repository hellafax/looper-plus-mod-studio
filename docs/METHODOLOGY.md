# Reverse-Engineering & Patching Methodology

This guide documents the end-to-end, AI-assisted engineering process—built in collaboration with **Google Antigravity** (powered by **Gemini**) paired with Ghidra MCP, Capstone, and physical hardware testing—used to deconstruct the **Sheeran Looper+** (`v2.0.0.16`) firmware updater, audit bootloader recovery safety, map the real-time audio DSP and UI layers, and build a zero-install browser-based firmware patcher.

It is written for curious musicians, embedded engineers, and future community contributors who want to understand *how* the mod was built—and the real-world pitfalls encountered along the way.

---

## 1. Lab Environment & Safety Hygiene

For this project, the analysis environment was split cleanly across two machines on a local network, orchestrated with **Google Antigravity (Gemini)**:

* **Analysis Host (Linux VM on a local-network Hyper-V server):** Accessed over SSH from the desktop. Hosted **Antigravity / Gemini** driving Ghidra (headless/MCP), Python 3, Capstone, `binwalk`, and local build/verification scripts.
* **Hardware Test Host (Windows 11 Desktop):** Physically connected to the Sheeran Looper+ via USB-B and 9V DC wall power, running Microsoft Edge / Chrome for **Sheeran Looper+ Mod Studio** testing. *(No Python or compilers needed to be installed on the Windows desktop—the browser tool was served over a local SSH port forward: `ssh -L 8080:127.0.0.1:8080 <user>@<linux-vm>`.)*

### Ground Rules Established Up Front
1. **Strict Read-Only Originals:** Stock vendor downloads lived in an immutable `<original-dir>` and were never modified; all analysis and extraction happened in `<work-dir>`.
2. **Zero Proprietary Binaries in Git:** `.gitignore` and automated CI tests (`tests/verify_repo.py`) block `*.rbin`, `*.bin`, `*.elf`, `*.exe`, `*.msi`, and Ghidra project files from ever being committed.
3. **Bootloader Audit Before Application Touch:** No application patching was attempted until the bootloader's flash protection and recovery paths were fully verified.

---

## 2. Deconstructing the Official Updater Installer

1. **Initial Reconnaissance:** Running `file`, `binwalk`, entropy analysis (`binwalk -E -N`), and `strings` against the official Windows updater (`v2.0.0.16`) revealed an installer wrapper containing both 32-bit and 64-bit MSI packages.
2. **Payload Extraction:** Extracting the MSI yielded the Windows updater executable (`PanelEXE`) and an uncompressed firmware image (`FirmwareFile` / `UpdateImage.rbin`, `839,456` bytes).
   * *Useful discovery for end users:* After running the official Windows updater normally, `UpdateImage.rbin` is already left on disk at `C:\Program Files (x86)\Sheeran\Looper + Firmware Updater\UpdateImage.rbin` (and on macOS inside `Sheeran Looper+ Firmware Updater.app/Contents/Resources/UpdateImage.rbin`)—meaning home users never need to unpack an MSI!
3. **Container Format (`!Rbn`):** Decompiling the updater's firmware parser in Ghidra revealed the inMusic/Rane `.rbin` container format: a 68-byte (`0x44`) region header (`!Rbn` magic, copyright, peripheral ID `0x0763001E`, region index, version, base address, size, IEEE CRC-32, chunk size, section count) followed by 16-byte section descriptors and raw, uncompressed ARM Cortex-M binary payloads.
4. **Round-Trip Verification:** We wrote `tools/rbin_tool.py` to unpack `UpdateImage.rbin` into Region 0 (`bootloader.bin`, `82,248` B) and Region 1 (`app.bin`, `757,040` B), then repacked them and verified a **byte-for-byte identical SHA-256 hash** against the original file.

---

## 3. Wrapping Scatter-Loaded ELFs & Bootloader Safety Audit

### Solving the Scatter-Load Problem for Ghidra
Raw Cortex-M flash images don't tell Ghidra where RAM-resident code lives. Inspecting the startup routine (`Reset_Handler`) exposed an ARM Compiler scatter-load table at `0x60086CE8` (6 entries) that copies hot DSP code into **ITCM** (`0x00000400`), copies UI/control code + C++ vtables into **OCRAM** (`0x20200000`), and decompresses initialized data into **DTCM** and **OCRAM** using ARM's `__decompress1` LZ77/zero-run algorithm.

* **Solution:** We added `--scatter-table` support (including a pure-Python `__decompress1` decoder) to `tools/rbin_tool.py`, producing `bootloader.elf` and `app.elf` with pre-populated `.itcm`, `.dtcm_data`, and `.ocram_*` segments and `.ARM.attributes` tagging ARMv7E-M (Cortex-M7).

### Bootloader Audit Verdict (`v1.1.0.23`)
Tracing `bootloader.elf` from `Reset_Handler` through the RBIN-over-MIDI-SysEx handler (`FUN_60017124`) confirmed **low brick risk** for Region 1 modifications:
* **No cryptographic signing / HAB / anti-rollback:** Integrity is checked strictly via **IEEE 802.3 CRC-32**.
* **Hardware write-protection:** The flash driver refuses writes below `0x6002D000`, protecting the Primary Bootloader, Active Secondary Bootloader (`0x6000A000`), and Factory Data (`0x6002B00C`).
* **Guaranteed recovery:** Invalid/interrupted Region 1 writes fall back automatically to **`UPDATE MODE`**, and holding **Encoder Push + FS 1 + FS 2** at power-up forces **`UPDATE MODE`** unconditionally.

---

## 4. Mapping Audio DSP, Controls & Code Caves (`app.elf`)

With `app.elf` loaded in Ghidra (2,444 functions, C++ RTTI intact):

1. **The Golden Audio Hook:** Tracing `CFixedPointStereoLooper` inside the real-time audio callback (`FUN_0001d3e0`) revealed a 3-channel post-looper mixer (`CFixedPointMixer<3>` at `0x200031F0`) that smoothly ramps Q14 gains (`0..0x4000`) for **Dry (`0x200031FC`)**, **Loop A (`0x200031FE`)**, and **Loop B (`0x20003200`)** every sample—alongside a built-in **128-step audio-taper LUT (`0x0002EAD2`)**. Cross-references confirmed nothing in stock firmware ever writes `0x200031FE` or `0x20003200` after boot!
2. **Unused Control Stubs:**
   * **MIDI CC (`0xB0`):** `FUN_2023f1c8` (`0x2023F1C8`) was an empty 8-byte stub (`return 0;` + 4 bytes padding), already called for both USB-MIDI and DIN MIDI.
   * **Idle 360° Encoder Turn:** `CPagePerformance::vtable[8]` (`0x202446A0` → `0x202171A9`) was an empty 8-byte stub (`return 1;` + 4 bytes padding).
3. **Zero-Size-Change Code Caves:** Scanning `app.bin` uncovered `972` bytes of zero-filled XIP Flash alignment padding at `0x600B6C34` (plus `1,744` bytes at `0x600B7130`), allowing our entire patch (`504` bytes) to live inside `app.bin` without changing its length or scatter-load table.

---

## 5. Designing a Safe, Browser-Configurable Thumb-2 Patch

Instead of dynamically assembling ARM instructions in JavaScript (which is fragile), we split the cave at `0x600B6C34` into two parts:
1. **`PATCH_CFG` (`0x600B6C34`, 16 bytes):** Plain data struct holding feature flags, CC numbers, knob step size, startup volume, and banner timeout—trivially editable in JavaScript.
2. **Pre-Verified Thumb-2 Machine Code (`0x600B6C44`, 488 bytes):** Generated by `tools/build_patch_blob.py` and **disassembled instruction-by-instruction with Capstone** (`203` instructions, zero gaps) in automated CI (`tests/verify_repo.py`).

For the host side, we built a single-file browser application — **Sheeran Looper+ Mod Studio** (`index.html`) — implementing the exact RBIN-over-MIDI-SysEx protocol (`0x70`/`0x71`, `0x73`, `0xC0–0xC8`), strictly enforcing **Region 1 only** flashing, verifying every stock hook byte before patching, and offering both a **Simple Wizard** and an **Advanced Studio** view.

---

## 6. Notable Pitfalls, Bugs & Lessons Learned

Documenting what broke—and how it was solved—is often the most valuable part of a reverse-engineering project:

1. **Ghidra `[FUNCTION_NOT_FOUND]` on Vtable-Only Functions:**
   * *Issue:* Some functions reached only through C++ vtables or jump tables weren't auto-created as functions by Ghidra.
   * *Fix:* Verified those addresses directly via Capstone Thumb-2 disassembly on `app.bin` / `bootloader.bin`.
2. **7-Bit SysEx Packing Bit Order:**
   * *Issue:* MIDI SysEx forbids bytes with bit 7 set (`>= 0x80`). Standard 7-bit packers vary in whether bit 0 or bit 6 of the MSB byte corresponds to the first payload byte.
   * *Fix:* Disassembling `FUN_60016f50` and `0x60012df2` in `bootloader.bin` confirmed **LSB-first** packing (`bit k` of `msb` = bit 7 of `data[k]`), which we verified with a 1..200-byte round-trip test in Node.js.
3. **ARM AAPCS 5th Argument & 8-Byte Stack Alignment:**
   * *Issue:* `FUN_2023f1c8(port, src, ch, cc_num, cc_val)` passes `cc_val` on the stack (`[sp, #0]`), and calling C++ UI helpers (`FUN_20217428`, `FUN_202200d8`) requires 8-byte SP alignment.
   * *Fix:* Pushed an even number of registers (`4` in `midi_cc_handler` → `cc_val` at `[sp, #16]`; `6` in `enc_handler` and `tick_handler`), and replaced a risky `snprintf` call with a small inline integer-to-ASCII `"LOOP VOL XXX%"` formatter.
4. **App-Mode `'s'` (`0x73`) Reboot Trap:**
   * *Issue:* Our initial Dry-Run Probe sent `0xC2` (`GetNumRegions`) right after `0x70`. When the pedal was in normal Play Mode, receiving `'s'` (`0x73`) immediately set `*(uint8_t*)0x20000001 = 1` and rebooted the pedal into `UPDATE MODE`!
   * *Fix:* Comparing `FUN_0001c668` (App) and `FUN_60016cfc` (Bootloader) revealed that `0x70`'s reply already identifies the mode via `info[+0x0C]` (`0x00000000` in Bootloader, non-zero App version in Play Mode). Checking `info[+0x0C]` first made the Dry-Run Probe 100% read-only.
5. **Windows 11 Chromium USB-MIDI (`winmm.dll`) Tab Freezes in Sheeran Looper+ Mod Studio:**
   * *Issue:* Assigning `midiIn.onmidimessage` inside `midiAccess.onstatechange` triggered an infinite Chromium re-entrancy loop; additionally, Windows `winmm.dll` can deadlock Chromium's MIDI thread whenever a USB-MIDI device reboots while connected.
   * *Fix:* Removed all auto-rebind and native `.close()` calls inside `onstatechange`, painted the green completion banner *before* sending `0xC1` reboot, and documented the clean Windows 11 workflow (enter `UPDATE MODE` before connecting, close/reopen tab after reboot).
6. **LCD `"LOOP VOL XX%"` Banner Flashing Only for ~0.25 Seconds:**
   * *Issue:* On our first live hardware test of Stage 1B, audio volume worked immediately, but `"LOOP VOL XX%"` vanished after a fraction of a second.
   * *Fix:* Decompiling `FUN_2021a3c0` (the main UI loop) revealed two surprises: (a) every 10 frames it hides `page + 0xD48` whenever Fade/Low-Storage are inactive, and (b) it calls `FUN_20217278` **directly** (`bl 0x20217278` at `0x2021A7E0`) rather than through `vtable[5]`. Redirecting `0x2021A7E0` through the now-unused 8-byte stub at `0x202171A8` to our `tick_handler` allowed us to re-assert banner visibility right before `FUN_2021ffe8` draws the LCD—giving a rock-solid, flicker-free banner for the exact configured timeout!
7. **Uninitialized OCRAM Tail State:**
   * *Issue:* `.ocram_bss` ends at `0x202517E0`, so RAM right after it is not zeroed on boot.
   * *Fix:* Guarded our 16-byte state struct with a 32-bit magic word (`0x534C5631`) initialized lazily on the first UI frame or MIDI CC event.

---

## 7. Progressive Hardware Validation

1. **Dry-Run Probe (`Stage 0`):** Verified `0x70`, `0xC2`, and `0xC4(0/1)` read back exact stock versions and CRCs (`v1.1.0.23` / `0xE9F28D07` and `v2.0.0.16` / `0xC2595026`) with zero flash writes.
2. **Minimal Hook (`Stage 1A`):** Flashed only the 8-byte MIDI CC hook (`0x2023F1C8`) + code cave (`0x600B6C34`) to Region 1, verifying CRC-32 validation and clean reboot.
3. **Full Release (`Stage 1B` / `v2.0`):** Flashed the 360° encoder + direct tick hook + auto-hiding `"LOOP VOL XX%"` LCD banner + MIDI CC `7`/`20`/`21`, confirming smooth, click-free independent loop playback volume on real hardware.

---

## 8. Reusable AI Prompt Playbook (Across Toolsets)

If you want to replicate this workflow on another embedded audio pedal or firmware update package, the prompts below are structured for high success across **Agentic IDEs** (Antigravity, Cursor, Claude Code) paired with **Ghidra MCP** and standard Linux CLI tools. Replace `<placeholders>` with your target details.

### Phase 1 — Read-Only Installer & Firmware Recon *(Terminal / Coding Agent)*
> ```text
> Keep everything strictly read-only and never modify anything in <original-dir>/.
> Inspect <work-dir>/<installer-or-firmware-file>:
> 1. Run `file`, `binwalk`, `binwalk -E -N` (entropy), and a targeted `strings` scan.
> 2. Identify any installer wrapper (MSI, Inno, NSIS, ZIP/CAB) and extract payloads into <work-dir>/extracted/.
> 3. Report magic bytes, header fields, checksums, whether the firmware is uncompressed/compressed/encrypted, and any clues about the target MCU/CPU architecture.
> 4. If a host updater binary is present, load it in @ghidra MCP and document the firmware container format and USB/MIDI/HID transfer protocol.
> ```

### Phase 2 — Container Tooling & Scatter-Loaded ELF Wrapping *(Python Coding Agent)*
> ```text
> Based on the documented firmware container format, write a non-destructive Python CLI tool (`tools/fw_tool.py`) with subcommands:
> - `inspect`: print headers, region offsets, base addresses, and verify CRC-32/checksums.
> - `unpack` / `pack [--regions]`: split regions and verify a byte-for-byte SHA-256 identical round-trip.
> - `wrap-elf [--scatter-table ADDR:COUNT]`: wrap raw ARM Cortex-M binaries into an ET_EXEC ELF with `.ARM.attributes`, vector-table symbols, and pre-populated RAM segments (supporting ARM scatter-load copy, zeroinit, and `__decompress1` RLE) so Ghidra auto-analyzes RAM-resident code and C++ RTTI.
> ```

### Phase 3 — Bootloader Safety & Recovery Audit *(Ghidra MCP Agent — Run BEFORE Touching App Code!)*
> ```text
> Using @ghidra on <work-dir>/firmware/bootloader.elf (strictly read-only):
> 1. Trace from Reset_Handler through the update/recovery state machine.
> 2. Verify every integrity or authentication check performed on the Application region both during flashing and at boot (e.g., CRC-32 only vs. RSA/ECDSA/HAB secure boot or anti-rollback).
> 3. Document flash write-protection boundaries (can the application region be flashed independently while leaving the bootloader untouched?).
> 4. Document every hardware recovery trigger (button-hold combos at power-on, invalid-CRC fallback, or software reboot commands) and give a clear brick-risk verdict.
> ```

### Phase 4 — DSP, UI & Control-Hook Mapping *(Ghidra MCP Agent on `app.elf`)*
> ```text
> Using @ghidra on <work-dir>/firmware/app.elf (strictly read-only):
> 1. Audio/DSP Path: Locate the main audio callback and mixer/looper classes (via C++ RTTI or audio strings). Identify exact RAM gain variables, LUTs, and whether playback gain is independent of dry passthrough and recording buffers.
> 2. Control Hooks: Locate unused stubs or jump tables for rotary encoders, footswitches, menus, and incoming MIDI (Note/CC/PC).
> 3. Persistence: Inspect how settings are stored (JSON/struct/flash sector limits) and check stock-rollback compatibility.
> 4. Code Caves: Scan the raw application binary for zero-filled/0xFF alignment padding inside existing bounds (zero size change) and recommend the lowest-risk Stage 1 PoC.
> ```

### Phase 5 — Verified Machine-Code Patch Generator *(Python + Capstone Agent)*
> ```text
> Write a self-contained Python patch builder (`tools/build_patch_blob.py`) targeting <MCU-ISA, e.g. ARMv7E-M Thumb-2> at code cave <0xADDRESS>:
> - Place a fixed 16-byte configuration struct (`PATCH_CFG`) at the start of the cave so parameters can be edited later without re-assembling instructions.
> - Enforce 8-byte AAPCS stack alignment before any C/C++ firmware calls and guard uninitialized RAM state with a 32-bit magic word.
> - Automatically disassemble every emitted instruction with Capstone (`CS_ARCH_ARM, CS_MODE_THUMB`), asserting zero disassembly gaps and printing exact symbol addresses and literal pool values.
> ```

### Phase 6 — Zero-Install Browser Flasher & Verification CI *(Frontend + QA Agent)*
> ```text
> Build a single-file, zero-dependency browser MIDI HTML app (`index.html` — e.g., Sheeran Looper+ Mod Studio) that:
> 1. Never bundles proprietary firmware — loads the user's own stock file locally, verifies expected CRC-32 and exact stock bytes at every hook site before patching.
> 2. Includes a prominent unofficial/no-warranty/at-own-risk disclaimer with a mandatory checkbox interlock before unlocking flashing.
> 3. Strictly enforces flashing the Application region ONLY (hard-blocking bootloader writes) and provides 1-click Stock Recovery + Read-Only Dry-Run Probe.
> 4. Offers both a Simple Wizard mode for everyday users and an Advanced Studio mode for live parameter tuning.
> 5. Add an automated test script (`tests/verify_repo.py`) and GitHub Actions CI that verify Capstone disassembly, byte-for-byte sync between the Python assembler and `index.html`, JS syntax/SysEx round-trips, and zero proprietary binaries in the repo.
> ```

### Tips That Consistently Improve AI Accuracy in Reverse Engineering
* **Always ask for Capstone disassembly verification:** Never trust hand-assembled hex bytes from an LLM without an automated Capstone decode + zero-gap assertion.
* **Separate "read-only audit" from "patch generation":** Forcing a dedicated bootloader safety audit first prevents premature patching and uncovers write-protection/recovery combos early.
* **Verify exact wire bit-order from disassembly:** For custom protocols (like 7-bit SysEx packing), ask the agent to cite the exact shift/mask instructions from the bootloader binary and write a 1..200-byte round-trip unit test.
* **Keep a strict Stage 0 → Stage 1A → Stage 1B progression:** Prove read-only communication first, then an 8-byte non-UI hook, then UI/display hooks—testing rollback safety at every step.
