# Sheeran Looper+ Mod Studio — Future Roadmap & Community Wish List

This roadmap aligns real-world **Sheeran Looper+** owner feedback (Reddit `r/LoopArtists`, `r/guitarpedals`, The Gear Page, YouTube reviews) and official `v2.0.0.16` documentation with verified hooks discovered inside `app.bin`.

---

## Official Baseline vs. Community Pain Points

* **What owners love:** Stadium-grade footswitches, intuitive 4-mode looping (`Single`, `Multi`, `Sync`, `Song`), 32-bit / 44.1 kHz audio, 128 loop slots (~4.1 GB internal SD), and class-compliant USB audio/MIDI.
* **Recurring community complaints & gaps:**
  1. **No independent loop / track volume control** (no physical track faders like Boss RC-500; no MIDI CC track volume like Sheeran Looper X's `CC 14` / `CC 15`). *(✅ Solved by **Sheeran Looper+ Mod Studio v2.0**!)*
  2. **Note-only MIDI implementation:** Hardcoded to 11 MIDI Notes (`7, 8, 11, 12, 17, 29, 34, 45, 49, 65, 66`) with zero stock MIDI CC support (a frequent frustration for Morningstar MC and Boss ES controller users).
  3. **No Kill-Dry / Dry Passthrough level** for parallel FX loops, mixers, or wet/dry rigs.
  4. **MIDI Clock sync quirks:** Syncs to individual *beats* rather than full 4/4 bars/measures, leading to downbeat drift with drum machines and DAWs.
  5. **Clunky preset / slot management** requiring the separate desktop File Converter app.
  6. **No onboard metronome / click track** and occasional **Multi-mode Track B-first** tracking quirks.

---

## Tier 1 — Quick Hits (High Value, Very Low Risk, Low Effort)

*All Tier 1 items fit directly inside existing zero-filled XIP Flash code caves (`468 B` still free in `0x600B6C34`, plus `1,744 B` untouched at `0x600B7130`) with zero edits to the real-time audio ISR (`FUN_0001d3e0`).*

| Rank | Feature | Community Pain Solved | Verified Firmware Hook | Effort / Risk |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Kill-Dry / Live Dry Level Control** (MIDI CC + Startup Toggle) | Players running parallel FX loops, mixers, or wet/dry rigs need to mute dry passthrough without losing Stereo output. | **`0x200031FC`** (`CFixedPointMixer<3>` Ch 0 = Live Dry target gain, adjacent to Loop A `0x200031FE`). ~10 instructions. | **Very Low / Very Low** |
| **2** | **Looper X Preset + MIDI CC Triggers for All Actions** | Morningstar MC / Boss ES users want standard MIDI CCs (`CC 14`/`15` for Track A/B volume like Looper X, plus CCs for Rec/Play, Stop, Undo, Fade, Reverse, Clear). | Extend `midi_cc_handler` (`0x600B6C44`) to forward CC ≥ 64 directly into `FUN_2023f318` (Note On dispatcher). | **Low / Very Low** |
| **3** | **Active-Track Mode for Round Dial** (Track A vs. Track B Balance) *(Implemented — awaiting hardware test)* | Solves the #1 Boss RC-500 comparison complaint ("no individual track faders") directly on the pedal. | Dereference `CParameter*` at `0x200032E8` (`*(u8*)(ptr + 4)`) in `enc_handler` (`0x600B6CD0`); selectable in Simple Wizard & Advanced Studio (`Both Loops` or `Active Track`). | **Low / Low** |
| **4** | **MIDI CC → Live LCD Banner** (`"LOOP VOL XX%"` / `"TRK A XX%"`) | Immediate visual confirmation on the 1.8" LCD when sweeping volume with an external MIDI expression pedal. | Read active `CPagePerformance*` (`*0x20018150`) and reuse verified `tick_handler` OSD overlay. | **Low / Very Low** |
| **5** | **1-Button "Solo Duck" Toggle** (MIDI CC / Unused Note Slot) | Instantly dips recorded loops by a configured % of the current volume (e.g., `65%` of current) while soloing, then restores the previous loop volume on the next press. | Store `duck_pct` in `PATCH_CFG` and `pre_duck_vol` in OCRAM state (`0x202517E0`); trigger via MIDI CC or unused Note On slots in `FUN_2023f318`. | **Low / Low** |

---

## Tier 2 — High-Value Medium Effort

| Rank | Feature | Community Pain Solved | Technical Path | Effort / Risk |
| :---: | :--- | :--- | :--- | :--- |
| **6a** | **✅ GitHub Pages Deployment** *(Complete)* | Removes all Python and local-server requirements for everyday musicians — open **[Sheeran Looper+ Mod Studio](https://hellafax.github.io/looper-plus-mod-studio/)** directly in Chrome/Edge. | Hosted from `main` branch via GitHub Pages (`pages-build-deployment`). | **Done / Zero Risk** |
| **6b** | **Standalone Native Desktop App & Pure-JS Dev Tooling** *(Optional)* | Optional compiled Windows `.exe` / macOS `.app` with auto-detection of `UpdateImage.rbin` and zero browser USB-MIDI quirks, plus eliminating Python from dev/verify workflows. | GitHub Actions release builds (Rust/Tauri or C++) + pure-JS build/verify script. | **Medium / Zero Risk** |
| **7** | **Browser-Based Slot & Settings Manager** (inside `index.html`) | Replaces the clunky official File Converter; browse all 128 slots, convert/rename WAVs, and visually edit `/.settings.json` over USB Mass Storage (`2:LOOPER`). | Pure browser File System Access API + WebAudio WAV converter — **zero firmware changes, zero brick risk**. | **Medium / Zero Risk** |
| **8** | **Persistent Loop Volume Across Power Cycles** | Remembers your last knob/MIDI volume automatically after power-off instead of resetting to Startup Volume. | Register `"LOOPVOL"` in `/.settings.json` (`FUN_20203418`), verifying total serialized JSON stays strictly ≤ 512 bytes (rollback-safe on stock). | **Medium / Low–Med** |
| **9** | **Independent Recording Input Trim (`REC LEVEL`)** | Prevents hot guitars/boosts from burying earlier layers and enables softer overdubs independent of live monitoring. | Scale `DAT_200028D8..28E4` before `CFixedPointStereoLooper::Process` inside ITCM `FUN_0001d3e0`. | **Medium / Medium** |
| **10** | **Native `LOOP VOL` / `REC LEVEL` Menu Entry (`CPageMenu`)** | Makes volume/trim adjustment feel 100% factory-native alongside `FADE`, `REVERSE`, and `SPEED`. | Add a `CMenuNode` entry in `FUN_20223988` modeled on `CMenuNodeFade` (`FUN_20214ce8`). | **Medium / Medium** |

---

## Tier 3 — Deep / High-Effort Engineering Projects

| Rank | Feature | Community Pain Solved | Technical Path | Effort / Risk |
| :---: | :--- | :--- | :--- | :--- |
| **11** | **MIDI Clock Bar-Boundary Quantization Fix** | Addresses the #1 Reddit technical complaint (MIDI Clock syncing to beats instead of full 4/4 measures). | Reverse-engineer & patch `FUN_2023fb70` (`0xF8` Clock), `FUN_2023fbf0` (`0xFA` Start), and `FUN_2023fbb0` (`0xF2` SPP) + DAW/drum-machine soak testing. | **High / Med–High** |
| **12** | **Simple Onboard Click / Metronome** | Frequently requested by solo performers migrating from Boss RC-500. | Inject a short click sample/impulse into the post-mixer path synced to internal timer / MIDI Clock. | **High / Medium** |
| **13** | **Multi-Mode Track-B-First Workflow Fix** | Resolves reported tracking edge cases when starting a loop on Track B before Track A in Multi mode. | Deep state-machine analysis inside `CFixedPointStereoLooper` and `FUN_2023ec38`. | **High / Med–High** |

---

## Bonus / Optional Community Extras

| Rank | Feature | Community Pain Solved | Verified Firmware Hook | Effort / Risk |
| :---: | :--- | :--- | :--- | :--- |
| **14** | **Custom MIDI Note Actions** (46 Unused Note Slots) | Lets Note-based MIDI controllers trigger custom actions beyond Solo Duck (#5)—e.g., Loop Volume presets (`25%/50%/75%/100%`) or Mute Track A/B. | Map any of the 46 unused slots in `FUN_2023f318`'s Note On jump table (`0x2023F4A2`). | **Low / Low** |
| **15** | **Custom Splash Screen & UI Icons** | Fun personalization (band logo, custom boot screen, high-contrast icons) with no audio or control risk. | Replace any of the ~30 uncompressed RGBA PNG assets embedded in `app.bin` (`0x24945–0x52F84`). | **Low–Med / Low** |

---

## Hardware Limitations (Not Solvable via Firmware)

The following common community requests are fixed by the **Sheeran Looper+ (`HG09`)** hardware and **cannot** be resolved via firmware or software mods:

* **Audio passthrough when powered off (true bypass):** Audio is routed digitally through the I2S codecs and DSP (`SAI1` / `SAI2` / `SAI3`) with no unpowered mechanical or latching-relay bypass path.
* **Dedicated headphone / cue output (isolated metronome or click track):** The hardware only provides Main Out (L/R) and USB Audio — there is no separate third analog output bus for a performer-only click. *(Related to Item #12 above.)*
* **Extra physical controls or larger display:** Fixed to the `HG09` hardware (Left/Right Footswitches, Round Dial, Main Level knob, external footswitch jack, and `160×128` LCD).
