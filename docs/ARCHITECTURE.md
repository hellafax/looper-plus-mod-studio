# Sheeran Looper+ Independent Loop Playback Volume Mod — Complete Project Summary

**Date:** December 2026  
**Target Hardware:** Sheeran Looper+ (`HG09`, Peripheral ID `0x0763001E`)  
**Target Firmware:** Application `v2.0.0.16` (Region 1) / Secondary Bootloader `v1.1.0.23` (Region 0)  
**Engineering Workflow:** AI-assisted reverse engineering, ARMv7E-M Thumb-2 patching, and browser tool development using **Google Antigravity** (**Gemini**) + Ghidra MCP + Capstone verification  
**Status:** ✅ **Verified working on real hardware** (independent click-free loop playback volume via Round Dial + auto-hiding `"LOOP VOL XX%"` / `"TRK A XX%"` LCD banner + MIDI CC `7`/`20`/`21` + configurable startup volume)

---

## 1. Project Goal & Open-Source Philosophy

### Objective
Add **independent recorded loop playback volume** separate from live dry guitar/mic monitoring on the Sheeran Looper+, controllable:
1. Directly on the pedal via the **360° navigation encoder** on the Play Screen (with live `"LOOP VOL XX%"` LCD overlay feedback), and
2. Externally via **USB-MIDI / DIN MIDI CC** (`CC 7` for Both Loops, `CC 20` for Track A, `CC 21` for Track B).

### Non-Redistribution Approach
Following the model of community pedal mods such as `lolgab/mods-for-legacy-headrush`, **no proprietary Sheeran Loopers / inMusic Brands firmware binaries are bundled or redistributed**. Instead, the browser-based **[Sheeran Looper+ Mod Studio](https://hellafax.github.io/looper-plus-mod-studio/)** ([`index.html`](../index.html)) runs 100% locally in Edge/Chrome: the user loads their own stock `UpdateImage.rbin` (already installed by the official updater on Windows at `C:\Program Files (x86)\Sheeran\Looper + Firmware Updater\UpdateImage.rbin`, or on macOS inside `Sheeran Looper+ Firmware Updater.app/Contents/Resources/UpdateImage.rbin`), customizes settings in the browser, and flashes **Region 1 (Application) only** directly over USB-MIDI.

---

## 2. Hardware & Firmware Architecture

### MCU & Memory Map
* **SoC / CPU:** NXP **i.MX RT106x** (ARM Cortex-M7, ARMv7E-M, Thumb-2, FPv5-D16)
* **External NOR Flash (1 MB FlexSPI1, `0x60000000–0x600FFFFF`):**
  * `0x60000000–0x60009FFF`: Primary Bootloader (write-protected)
  * `0x6000A000–0x60029FFF`: Active Secondary Bootloader `v1.1.0.23` (write-protected; Factory Data/Serial Number at `0x6002B00C` / `0x60029800`)
  * `0x6002A000–0x6002AFFF`: Region Table (24-byte entries at `0x6002A000 + region_idx * 0x18`)
  * `0x6002D000–0x60044FFF`: Region 0 staging slot (`bootloader.bin`, `82,248` B, CRC-32 `0xE9F28D07`)
  * `0x60045000–0x600FDD2F`: Region 1 Main Application `v2.0.0.16` (`app.bin`, `757,040` B, CRC-32 `0xC2595026`)
  * `0x600FDD30–0x600FFFFF`: `8,912` B unused flash headroom before 1 MB cap
* **App Scatter-Load Table (`0x60086CE8`, 6 entries):**
  * `.itcm`: flash `0x60087010` → runtime `0x00000400–0x00030024` (`195,620` B, raw copy)
  * `.dtcm_data`: flash `0x600B7000` → runtime `0x20000000–0x20002800` (`10,240` B, `__decompress1` RLE `302 B → 10,240 B`)
  * `.ocram_2`: flash `0x600B7800` → runtime `0x20200000–0x202463C0` (`287,680` B, raw copy; `flash = ocram - 0x20200000 + 0x600B7800`)
  * `.ocram_3`: flash `0x600FDBC0` → runtime `0x202463C0–0x20251590` (`45,520` B, `__decompress1` RLE `363 B → 45,520 B`)
  * `.dtcm_bss`: `0x20002800–0x20029964` (`160,100` B zeroinit)
  * `.ocram_bss`: `0x20251590–0x202517E0` (`592` B zeroinit)
* **Verified Zero-Filled XIP Flash Code Caves (inside existing `app.bin`, zero size change):**
  * `0x600B6C34–0x600B6FFF` (**972 B**, `app.bin +0x71C34`) — Primary code cave used by our patch (**504 / 972 B used**).
  * `0x600B7130–0x600B77FF` (**1,744 B**, `app.bin +0x72130`) — Secondary unused cave available for Stage 2.

---

## 3. `.rbin` Container & RBIN-over-MIDI-SysEx Protocol

### `.rbin` Format (`!Rbn` = `0x6E625221`)
* 68-byte (`0x44`) region header (`magic`, 32-byte copyright, `peripheral_id`, `region_index`, `version_u32`, `base_addr`, `data_size`, `region_crc32`, `total_chunk_size`, `num_sections`)
* `num_sections` × 16-byte section descriptors (`target_addr`, `length`, `crc32`, `data_offset`)
* Uncompressed raw ARM Cortex-M binary payload verified by standard **IEEE 802.3 CRC-32**.

### RBIN-over-MIDI-SysEx Wire Protocol
* **7-Bit Packing (`FUN_60016f50` / `0x60012df2`):** Every group of up to 7 raw bytes `b[0..n-1]` is encoded as 1 MSB byte `m = sum(((b[k] >> 7) & 1) << k)` followed by `b[0] & 0x7F .. b[n-1] & 0x7F`.
* **Device Info Inquiry (`'p'` = `0x70`):**
  * Host → Pedal: `F0 00 00 17 70 F7`
  * Pedal → Host: `F0 00 00 17 71 <7-bit-packed 68-byte struct> F7`
    * `+0x00`: `peripheral_id` (`0x0763001E`)
    * `+0x08`: Secondary Bootloader version (`v1.1.0.23`)
    * `+0x0C`: **Application version** — `0x00000000` in Bootloader `UPDATE MODE`; non-zero (`0x02000010`) in normal App Mode!
    * `+0x10`: `serial_num_u32` (required in all `'s'` command headers)
    * `+0x1C`: ASCII model (`"Sheeran Looper +"`)
    * `+0x30`: ASCII serial string
* **RBIN Command Envelope (`'s'` = `0x73`):**
  * Frame: `F0 00 00 17 73 <7-bit-packed( [peripheral_id:u32_le] [serial_num_u32:u32_le] [cmd...] )> F7`
  * **Important App-Mode behavior (`0x2023DD28`):** Receiving `'s'` (`0x73`) while in App Mode sets `*(u8*)0x20000001 = 1` and immediately reboots the pedal into `UPDATE MODE`.
  * Bootloader commands (`FUN_60017124`): `0xC2` GetNumRegions (`→ 0x84`), `0xC4` GetRegion (`→ 0x83`), `0xC5` StartRegionWrite (`→ 0x81`), `0xC6` WriteChunk with CRC-32 ACK (`→ 0x81 + chunk_crc32`), `0xC8` ValidateRegion & commit table (`→ 0x81 + region_crc32`), `0xC1` Finish & Reboot, `0xC0` Cancel.

---

## 4. Bootloader Safety Audit & Physical Recovery Combos

* **Integrity Check:** Strictly **IEEE 802.3 CRC-32** — no cryptographic signatures, no HAB secure boot, no anti-rollback version locks.
* **Write Protection:** Bootloader flash driver refuses writes below `0x6002D000`, protecting Primary Bootloader (`0x60000000`), Active Secondary Bootloader (`0x6000A000`), and Factory Data (`0x6002B00C`).
* **Automatic Failsafe:** Interrupted or invalid Region 1 flashes automatically fall back to `UPDATE MODE`.
* **Verified Physical Power-On Combos (DTCM Switches Table `0x200000C8`):**
  * ✅ **Encoder Push + FS 1 (Left) + FS 2 (Right)** (`btn 2 + 3 + 4`): Bootloader **`UPDATE MODE`** (safe recovery)
  * ℹ️ **Encoder Push + FS 1** (`btn 2 + 3`): App **Factory Test Mode** (`CPageTest`)
  * ⚠️ **Encoder Push + FS 2** (`btn 2 + 4`): App **Factory Reformat** (*avoid unless intentionally wiping stored loops/settings*)

---

## 5. Audio DSP, Gain Path & Control Hooks

### Audio & Gain Path (`FUN_0001d3e0`)
* **`CFixedPointStereoLooper`** (vtable `0x0002E8A4`, `Process = FUN_00011d00`):
  * Loop A @ `0x20002BB0` → `DAT_20002904` / `DAT_20002908`
  * Loop B @ `0x20002ED0` → `DAT_2000290C` / `DAT_20002910`
  * Fade/Mute/Solo use internal per-looper float ramp (`looper + 0x270`). Recording input is summed into the loop buffer *before* playback scaling.
* **`CFixedPointMixer<3>` (`0x200031F0`, vtable `0x2024465C`) — The Core Hook:**
  * Called every sample (`0x20216CE0` → `FUN_0000c578`), smoothly ramping 3 `uint16_t` Q14 gains (`0..0x4000`, `0x4000` = `0 dB` unity) with zero zipper noise:
    * Ch 0 (Live Dry Passthrough): target `0x200031FC` → smoothed `0x20003202`
    * Ch 1 (**Loop A Playback**): target **`0x200031FE`** → smoothed `0x20003204`
    * Ch 2 (**Loop B Playback**): target **`0x20003200`** → smoothed `0x20003206`
  * Built-in **128-entry audio-taper Q14 LUT at `0x0002EAD2–0x0002EBD0`** (`table[0] = 0x0000` .. `table[127] = 0x4000`).
  * Nothing in stock firmware ever writes `0x200031FE` or `0x20003200` after boot init (`FUN_2023e9c0`) — giving 100% independent loop playback volume with zero ISR edits, zero effect on live dry passthrough, and zero effect on recorded WAV files.

### Control & UI Hooks
* **MIDI CC (`0xB0`):** `FUN_2023f1c8` (`0x2023F1C8`) — completely unused 8-byte stub (`movs r0, #0; bx lr` + 4B padding), called for both USB-MIDI (`FUN_2023db60`) and DIN MIDI (`0x0001E58C`) with `(r0=port, r1=src_idx, r2=channel, r3=cc_num, [sp]=cc_val)`.
* **Idle-Screen 360° Encoder Turn:** `CPagePerformance::vtable[8]` (`0x202446A0` → `0x202171A9`) — completely unused 8-byte stub (`movs r0, #1; bx lr` + 4B padding).
* **LCD Status Banner & Frame Tick:** `CPagePerformance` displays status text in `page + 0xD90` (widget `page + 0xD78`, visibility `FUN_20217428(page, show)`). Because `FUN_2021a3c0` hides the banner every 10 frames when Fade is inactive and calls `FUN_20217278` directly at `0x2021A7E0`, hooking `0x2021A7E0` (`bl #0x202171A8` → trampoline → `tick_handler`) keeps `"LOOP VOL XX%"` solid with zero flicker for the configured timeout, then auto-hides it cleanly.
* **Settings Persistence (for future Stage 2):** Global `/.settings.json` uses a 2 MB circular 512-byte sector log on the internal FAT32 SD (`ArduinoJson::StaticJsonBuffer<2048>`, hard ≤ 512-byte serialized JSON cap; unknown keys ignored on stock rollback).

---

## 6. Implemented Patch Layout (`0x600B6C34`, 628 / 972 Bytes)

* **`0x600B6C34` (16 B) — Browser-Editable `PATCH_CFG` Struct:**
  * `+0x00`: `magic` (`0x53`)
  * `+0x01`: `flags` (`bit0`: midi_en, `bit1`: enc_en, `bit2`: osd_en, `bit3`: midi_omni, `bit4`: enc_invert, `bit5`: enc_active_track [`0` = Both Loops, `1` = Active Track A/B])
  * `+0x02..0x04`: `cc_both` (`7`), `cc_loop_a` (`20`), `cc_loop_b` (`21`) (`255` = disabled)
  * `+0x05`: `enc_step` (`1..16`, default `4`)
  * `+0x06`: `init_vol` (`0..127`, default `127` = `100%`)
  * `+0x07`: `osd_secs` (`1..10`, default `2`)
* **`0x600B6C44` (612 B) — Capstone-Verified Thumb-2 Handlers (8-byte AAPCS stack aligned):**
  * `midi_cc_handler` (`0x600B6C45`) — syncs `vol_step_a` / `vol_step_b` on `CC 7`/`20`/`21`
  * `enc_handler` (`0x600B6CD1`) — supports Both Loops (`"LOOP VOL XX%"`) and Active Track (`*(u8*)(*(u32*)0x200032E8 + 4)`, `"TRK A XX%"` / `"TRK B XX%"`)
  * `tick_handler` (`0x600B6DFD`)
* **RAM State (`0x202517E0`, 16 B in unused OCRAM tail):** `magic` (`0x534C5631`), `vol_step_a` (`+4`), `osd_active` (`+5`), `vol_step_b` (`+6`), `osd_start` (`+8`, `*0x401EC024`).
* **Patch Sites in `app.bin`:**
  * `0x71C34` (`0x600B6C34`): 16 B `PATCH_CFG` + 612 B code blob
  * `0xB19C8` (`0x2023F1C8`): 8 B trampoline → `midi_cc_handler`
  * `0xB6EA0` (`0x202446A0`, Stage 1B+): 4 B `vtable[8]` → `enc_handler`
  * `0xB6E94` (`0x20244694`, Stage 1B+): 4 B `vtable[5]` → `tick_handler`
  * `0x8CFE0` (`0x2021A7E0`, Stage 1B+): 4 B `bl #0x202171A8`
  * `0x899A8` (`0x202171A8`, Stage 1B+): 8 B trampoline → `tick_handler`

---

## 7. Deliverables & Repository Files

| File | Description |
| :--- | :--- |
| `index.html` | Self-contained **Sheeran Looper+ Mod Studio (`v2.0`)** — zero-install browser app (Edge/Chrome) with Simple Wizard + Advanced Studio views, legal/safety disclaimer, read-only Dry-Run Probe, live configuration builder, progressive stages (Stage 0 / 1A / 1B / Final Release), Region-1-only flasher, 1-click Stock Recovery, Disconnect / Exit Update Mode, and Live MIDI CC Tester. |
| `tools/build_patch_blob.py` | Explicit ARMv7E-M Thumb-2 assembler & Capstone verifier for the 488-byte code blob. |
| `tools/rbin_tool.py` | CLI tool to inspect, unpack, repack (`--regions`), verify round-trip, and ELF-wrap (`--scatter-table` with `__decompress1` RLE support) `.rbin` firmware images. |
| `firmware/manifest.json` | Region 0 & Region 1 metadata, offsets, lengths, and stock CRC-32 checksums (no proprietary binary payload). |
| `docs/PROJECT_SUMMARY.md` | This comprehensive technical reference & project summary. |

---

## 8. Key Engineering Lessons & Future Roadmap

* **Windows 11 Chromium USB-MIDI Quirk:** Chromium's `winmm.dll` backend can freeze a browser tab when a USB-MIDI device resets its USB controller while **Sheeran Looper+ Mod Studio** has an active MIDI session. Resolved cleanly by (1) using `info[+0x0C]` in `0x70` so Dry-Run Probe never triggers an App-Mode reboot, (2) removing blocking `.close()` calls inside `onstatechange`, and (3) painting the green `"FLASH COMPLETE"` status *before* sending `0xC1`.
* **Future Stage 2 Ideas:**
  1. Persist `"LOOPVOL"` in `/.settings.json` (verifying total JSON stays ≤ 512 bytes).
  2. Trigger `"LOOP VOL XX%"` LCD feedback on external MIDI CC changes as well as encoder turns.
  3. Optional `LOOP VOL` and `REC LEVEL` entries in `CPageMenu`.
  4. ~~Publish as an open-source GitHub repo with GitHub Pages hosting `looper_studio.html`.~~ *(✅ Complete — live at [https://hellafax.github.io/looper-plus-mod-studio/](https://hellafax.github.io/looper-plus-mod-studio/))*
