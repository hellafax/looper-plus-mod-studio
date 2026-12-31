# Sheeran Looper+ — Firmware Reverse-Engineering Discoveries

This reference collects all technical findings, memory addresses, hidden features, protocol details, and unused hooks discovered during analysis of **Sheeran Looper+ `v2.0.0.16`** (`app.bin`) and **Secondary Bootloader `v1.1.0.23`** (`bootloader.bin`) for future modding and community review.

---

## 1. Hidden / Undocumented Power-On Key Combos

Physical switch IDs in the DTCM switch table (`0x200000C8`, 12 entries × 12 bytes):
* **ID `2`:** 360° Encoder Push (`0x2020D7C9`)
* **ID `3`:** Footswitch 1 — Left (`0x2020D109`)
* **ID `4`:** Footswitch 2 — Right (`0x2020D109`)
* **ID `8`:** Power switch (`0x2020CB79`)
* **IDs `9–13`:** Audio jack / wall-power detect switches
* **IDs `14–15`:** External footswitches (`0x2020D881`)

Confirmed power-on button holds:

| Hold at Power-On | Handler | Mode Entered | Notes |
| :--- | :--- | :--- | :--- |
| **Encoder Push + FS 1 + FS 2** (`2+3+4`) | Bootloader `CheckButton` | **`UPDATE MODE`** | Safe recovery & RBIN-over-SysEx flashing |
| **Encoder Push + FS 1** (`2+3`) | App `FUN_2023b760` | **Factory Test Mode (`CPageTest`)** | Runs SD card & SEMC SDRAM hardware self-tests |
| **Encoder Push + FS 2** (`2+4`) | App `FUN_2023b760` | **Factory Reformat (`CPageFormat`)** | ⚠️ **Erases user loops/settings if confirmed!** |

---

## 2. Audio DSP Pipeline & Gain Hooks (`FUN_0001d3e0`)

The main real-time audio callback runs from ITCM at **`0x0001D3E0`**:

1. **Dry & Record Input Routing:**
   * Live Dry L/R: `DAT_200028FC` / `DAT_20002900`
   * Loop A Record Input L/R: `DAT_200028D8` / `DAT_200028DC` (gated by `DAT_200028F3..28F4`)
   * Loop B Record Input L/R: `DAT_200028E0` / `DAT_200028E4` (gated by `DAT_200028F5..28F6`)
2. **Dual Stereo Loopers (`CFixedPointStereoLooper`, vtable `0x0002E8A4`, `Process = FUN_00011d00`):**
   * **Loop A** instance: `0x20002BB0` → outputs `DAT_20002904` (L) / `DAT_20002908` (R)
   * **Loop B** instance: `0x20002ED0` → outputs `DAT_2000290C` (L) / `DAT_20002910` (R)
   * Internal Fade/Mute/Solo uses per-looper float ramp `*(float*)(looper + 0x270)` → target `looper + 0x26C` by step `looper + 0x274` (`0.0 ↔ 1.0`, driven by `FUN_2023ec38` and `FUN_00013048`).
   * Internal headroom scalar `*(uint32_t*)(looper + 0x280)` (initialized `0x100`) prevents internal clipping.
   * Recording overdubs are crossfaded over 192 samples (`0xC0`, `looper + 0x214`) *before* playback scaling.
3. **Output Routing (`DAT_200028F7`):**
   * `0` = **Mono** (`(L + R) * 44 / 64`)
   * `1` = **Stereo**
   * `2` = **Split** (Dry summed to Right; Loops A & B summed to Left)
4. **3-Channel Post-Looper Mixer (`CFixedPointMixer<3>` @ `0x200031F0`, vtable `0x2024465C`):**
   * Invoked every sample (`0x20216CE0` → `FUN_0000c578`), smoothly ramping three `uint16_t` Q14 gains (`0..0x4000`, `0x4000` = `16384` = `0 dB` unity):
     * **Ch 0 (Live Dry):** target `0x200031FC` → smoothed `0x20003202`
     * **Ch 1 (Loop A):** target **`0x200031FE`** → smoothed `0x20003204`
     * **Ch 2 (Loop B):** target **`0x20003200`** → smoothed `0x20003206`
   * Mix formula: `out = (Dry * g0 + LoopA * g1 + LoopB * g2) >> 14`.
   * **Built-in 128-entry audio-taper Q14 LUT at `0x0002EAD2–0x0002EBD0`** (`table[0] = 0x0000` .. `table[127] = 0x4000`), wired to `DAT_20003208` in `FUN_2023e9c0`.
   * **Key Discovery:** Stock firmware never writes `0x200031FE` or `0x20003200` after boot initialization!
5. **Master Output Level (`CFixedPointLevel` @ `0x20003210`):**
   * `Process = FUN_0000c5e0`, `SetLevel = FUN_0000c7b0`. Runs *after* Dry + Loops + USB Audio playback; driven by Pot 0 (Main Level knob, `0x2020D839`, DSP param `10` via `FUN_0001d788`).

---

## 3. UI, Encoder, Menu & MIDI Discoveries

### Pots & 360° Encoder (`0x20000020`, 3 entries × 12 bytes)
* **ID `0`:** Main Level knob (`0x2020D839`)
* **ID `1`:** Battery / Power ADC (`0x2020D5F9`)
* **ID `2`:** 360° Rotary Encoder (`0x2020DAE9` → `FUN_202186C0(&CGUI, delta)` → `current_page->vtable[8](page, delta)`, where `delta` is signed `+1`/`-1`).

### `CPagePerformance` Vtable (`0x20244680`) & Status Overlay
* `vtable[5]` (`0x20244694` → `0x20217279`): `CPagePerformance::tick` (`FUN_20217278`), also called **directly** by the main UI loop `FUN_2021a3c0` at `0x2021A7E0` right before LCD render `FUN_2021ffe8`.
* `vtable[8]` (`0x202446A0` → `0x202171A9`): **Unused stub** (`movs r0, #1; bx lr` + 4 bytes zero padding).
* `vtable[9]` (`0x202446A4` → `0x202170E9`): Encoder Push (short press = assigned `ENC PUSH` via `FUN_2023ec38`; long press ≥ 500 ms = open `CPageMenu`).
* **Status Banner Overlay (`page + 0xD48`):**
  * Text buffer: `page + 0xD90` (32 bytes), pointer stored at `page + 0xD7C`, label widget at `page + 0xD78` (redrawn via `FUN_202200d8`).
  * Visibility helpers: `FUN_20217428(page, show)` (teal `0x1109` RGB565, used for Fade Out) and `FUN_20217448(page, show)` (red `0xF800` RGB565, used for low storage).
  * **Important Quirk:** Every 10 UI frames, `FUN_2021a3c0` hides `page + 0xD48` when Fade/Low-Storage are inactive—so custom banners must re-assert visibility before `FUN_2021ffe8` renders!

### Main Menu Tree (`FUN_20223988`, `CPageMenu`)
Top-level nodes: `FADE` (`CMenuNodeFade` @ `FUN_20214ce8` → `FADETIME`), `REVERSE`, `SPEED`, `SAVE`, `LOAD`, `DELETE` (`CMenuNodeFileIO`), `LOGIC`, `MODE`, `ASSIGN` (`FS 1`, `FS 2`, `ENC PUSH`), `MIDI` (`SOURCE`, `CHANNEL`, `CLOCK`, `EXT CTRL`), `OUTPUT`, `USB`, `TIME OUT`, `ABOUT`.

### Incoming MIDI Dispatcher (`FUN_2023db60` USB-MIDI + `0x0001E58C` DIN MIDI)
* `0x80` Note Off → `FUN_2023f1d0`
* `0x90` Note On → `FUN_2023f318` (filters on `DAT_20000013 == 0` [EXT CTRL], `DAT_20000010 == src` [SOURCE], `DAT_20000011 == 0 || DAT_20000011 == ch` [CHANNEL]; `tbh` jump table at `0x2023F4A2` covering notes `7..79` — **24 mapped notes** [`7` Stop, `8` Stop B, `11` Rec+Play, `12` Rec+Play B, `17` Speed, `29` Reverse, `34` Fade, `45` Undo/Redo, `49` Clear, `65` Next Slot, `66` Prev Slot, `67–69` Solo A/B/Cur, `70–72` Mute A/B/Cur, `73–76` Mode Single/Multi/Sync/Song, `77` Track Focus, `78–79` Select Track A/B], leaving **49 unused slots** in `7..79`).
* **`0xB0` Control Change (MIDI CC) → `FUN_2023f1c8` (`0x2023F1C8`):** **Completely unused 8-byte stub on stock firmware** (`movs r0, #0; bx lr` + 4B padding; zero stock MIDI CCs exist). Hooked by **Sheeran Looper+ Mod Studio** for `CC 7` (Both Loops), `CC 20` (Track A), and `CC 21` (Track B) from *both* USB-MIDI and DIN MIDI with `(r0=port, r1=src_idx, r2=channel, r3=cc_num, [sp]=cc_val)`.
* `0xC0` Program Change → `FUN_2023fb20` (loads saved Loop Slot `0..127` via `FUN_2021a3b0`).
* `0xF2 / 0xF8 / 0xFA / 0xFC` → MIDI SPP / Clock / Start / Stop.

### App-Mode SysEx (`0x2023DC28` / `0x2023DD28`)
* `F0 00 00 17 70 F7` (`'p'`): Returns 68-byte device info (`'q'` = `0x71`) with `info[+0x0C] = 0x02000010` (non-zero in App Mode, `0` in Bootloader `UPDATE MODE`).
* `F0 00 00 17 72 F7` (`'r'`) and `F0 00 00 17 73 ... F7` (`'s'`): Sets `*(uint8_t*)0x20000001 = 1` and reboots into Bootloader `UPDATE MODE`.

### Active Track & Looper Mode Parameters (`0x200032D0` Global Param Manager)
* **`DAT_200032e8` (`0x200032E8`, `CParameter*` pointer at `0x200032D0 + 0x18`):** Points to the active-track `CParameter` object (NOT a raw integer).
  * Value at `(*(uint32_t*)0x200032E8) + 0x04` (type tag at `+0x08`: `0` = `u32`, `1` = `u8`, `2` = `float`): **`0` = Track A** (`0x20002BB0`), **`1` = Track B** (`0x20002ED0`). No other values are ever written.
  * Mode behavior (`DAT_200032e4`): `SINGLE` (`0`) always forces active track to `0` (Track A) and blocks toggling in `FUN_2020d710`; `MULTI` (`1`), `SYNC` (`2`), and `SONG` (`3`) preserve active track across switches. `LoadSlot` (`FUN_20218d10`) and Clear All (`0x2020b422`) reset to `0`.
  * Fixed-RAM mirror flags updated by `CPagePerformance` observer `0x20216eb8`: `0x20002C2D` (`u8`, Track A active) and `0x20002F4D` (`u8`, Track B active).

---

## 4. Settings Persistence (`/.settings.json`)

* **Global (`/.settings.json`, `FUN_20213288` / `FUN_20212b40` / `FUN_202126e0`):**
  * Pre-allocated **2 MB (`0x200000`) circular log** on internal FAT32 SD; appends one **512-byte sector** per save using `ArduinoJson::StaticJsonBuffer<2048>`.
  * **Hard Cap:** Serialized JSON must fit in **≤ 512 bytes** (logs `"JSON string does not fit in an SD sector!"` if exceeded). Currently serializes 31 (`0x1F`) parameters registered in `FUN_20203418` (`0x20003504..0x20003A54`).
  * **Rollback-Safe:** `ArduinoJson` ignores unknown keys if rolled back to stock firmware.
* **Per-Slot (`/%03u/.settings.json`, `FUN_20213930`):** Stores 3 per-slot metadata bytes (`param_2[3..5]`).

---

## 5. Free Flash & RAM Map for Future Mods

| Region | Address Range | Size | Notes |
| :--- | :--- | :--- | :--- |
| **XIP Flash Cave 1** | `0x600B6C34–0x600B6FFF` | **972 B** | Zero-filled alignment padding inside `app.bin` (`+0x71C34`). **628 B used** by Sheeran Looper+ Mod Studio (`344 B` still free!). |
| **XIP Flash Cave 2** | `0x600B7130–0x600B77FF` | **1,744 B** | Zero-filled alignment padding inside `app.bin` (`+0x72130`). **100% free.** |
| **NOR Flash Tail** | `0x600FDD30–0x600FFFFF` | **8,912 B** | Unused flash after `app.bin` before 1 MB NOR cap (requires growing Region 1 size). |
| **ITCM Tail** | `0x00030024–0x0003FFFF` | ~64 KB | Free zero-wait-state RAM for hot DSP hooks. |
| **DTCM Tail** | `0x20029964–0x2003FFFF` | ~90 KB | Free data RAM below stack (`0x20040000`). |
| **OCRAM Tail** | `0x202517E0–0x2027FFFF` | ~190 KB | Free RAM (`0x202517E0..0x202517EF` used by Sheeran Looper+ Mod Studio state). |

---

## 6. Future Mod Ideas & Roadmap

Planned features and community mod ideas derived from these discoveries — including persistent `"LOOPVOL"` settings, MIDI-triggered LCD banners, `REC LEVEL` trim, `CPageMenu` integration, custom splash/icon swaps, and unused MIDI Note On slots — are tracked in a single place: **[`docs/ROADMAP.md`](ROADMAP.md)**.
