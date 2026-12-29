# Sheeran Looper+ (`HG09`) — Hardware & Software Architecture

This document summarizes the hardware platform and embedded software stack of the **Sheeran Looper+** (internal board codename **`HG09`**), derived from static analysis of Secondary Bootloader `v1.1.0.23` and Main Application `v2.0.0.16`.

---

## 1. Hardware Architecture

| Subsystem | Verified Firmware Details |
| :--- | :--- |
| **Main MCU** | **NXP i.MX RT106x** (ARM Cortex-M7, 32-bit little-endian, ARMv7E-M Thumb-2 + FPv5-D16). Internal FlexRAM configured via `IOMUXC_GPR_GPR17 = 0xFFFFAAAA` as **256 KB ITCM** (`0x00000000`), **256 KB DTCM** (`0x20000000`), and **512 KB OCRAM** (`0x20200000`). |
| **NOR Flash** | **1 MB FlexSPI1 QSPI NOR Flash** (`0x60000000–0x600FFFFF`, 4 KB erase sectors). Holds Primary Bootloader, Secondary Bootloader, Region Table, Factory Data, and Main Application. |
| **External RAM** | **External SDRAM** on the i.MX RT `SEMC` bus (verified by `SDRAM TEST` in `CPageTest`). Used for real-time stereo audio loop recording/playback buffers. |
| **Internal Storage** | **Internal SD Card** formatted **FAT32** (volume label `2:LOOPER`). Stores saved loops (`LoopA.wav` / `LoopB.wav` per slot & mode) and JSON settings (`/.settings.json`, `/%03u/.settings.json`). Exposed to host PCs via USB Mass Storage (`USBD_MSC`). |
| **Audio I/O** | **I2S Audio Codecs** over `SAI1` / `SAI2` / `SAI3` with startup ADC self-calibration. Supports stereo **Mic**, **Instrument**, **Record**, and **Main Out** paths, plus **USB Audio** streaming. |
| **Display** | **`160×128` SPI Color TFT LCD** (`ST7735S` controller, driven by `Rane::gl::ST7735SScreen` / `CScreenHG09`, RGB565 color format). |
| **Co-Processor & Controls** | Auxiliary **Microchip PIC** microcontroller (queried over SPI/bit-bang with a dedicated reset line; reports its own 4-part firmware version), plus scanned **footswitches (`FS 1`, `FS 2`)**, **360° push-encoder**, **Main Level potentiometer**, and **external footswitch jack (`EXT CTRL`)**. |
| **Connectivity** | **USB Device** (`VID 0x0763 / PID 0x001E`, `"HeadRush"` / `"Sheeran Looper +"`) providing **USB-MIDI** (class-compliant), **USB Audio**, and **USB Mass Storage (MSC)**; plus hardware **3.5mm TRS/DIN MIDI** (`Looper + DIN`, `CLOCK`, `CHANNEL`) and internal **UART debug console** (`LPUART1`). |
| **Power Management** | Dual **Wall (9V DC) / Battery (AA)** power detection (`WALL` / `BATTERY`, `CPowerIcon`, `CPageLowPower`), configurable idle auto-timeout (`TIME OUT`), two-stage low-power mode (`Entering low power mode` / `Deep low power mode`), and controlled software power-down (`Powering down...`). |

---

## 2. Boot Chain (3 Stages in 1 MB FlexSPI1 NOR Flash)

| Address Range | Size | Component | Write-Protected? |
| :--- | :--- | :--- | :--- |
| `0x60000000–0x60009FFF` | 40 KB | **Primary Bootloader** (factory-burned) | **Yes** (`< 0x6002D000`) |
| `0x6000A000–0x60029FFF` | 128 KB | **Active Secondary Bootloader (`v1.1.0.23`)** | **Yes** (`< 0x6002D000`) |
| `0x6002A000–0x6002AFFF` | 4 KB | **Region Table** (24-byte entries @ `0x6002A000 + idx * 0x18`) | Updated only via `0xC8` |
| `0x6002B000–0x6002CFFF` | 8 KB | **Factory Data / Serial Number** (`0x6002B00C`) | **Yes** (`< 0x6002D000`) |
| `0x6002D000–0x60044FFF` | 96 KB | **Region 0 Staging Slot** (`bootloader.bin`, `82,248 B`) | Writable via RBIN |
| `0x60045000–0x600FDD2F` | ~739 KB | **Region 1 Main Application (`v2.0.0.16`, `757,040 B`)** | Writable via RBIN |
| `0x600FDD30–0x600FFFFF` | 8,912 B | Free flash tail before 1 MB driver cap | — |

### Bootloader Execution Flow (`v1.1.0.23`)
1. Relocates itself into **ITCM (`0x00000400`)** at boot so it can safely erase and program NOR flash.
2. Checks `SNVS_LPGPR[0]` (`0x400D4100`, set by App Mode when rebooting for update) and the **3-button hardware hold combo** (`Encoder Push + FS 1 + FS 2`).
3. Validates the 2-entry **Region Table** at `0x6002A000` using **IEEE 802.3 CRC-32 only** (no cryptographic signature, no NXP HAB secure boot, no anti-rollback version lock).
4. If Region 1 is valid and no update flag/combo is set, jumps to `*(uint32_t*)0x60045404`; otherwise stays in **`UPDATE MODE`** listening for RBIN-over-MIDI-SysEx (`F0 00 00 17 73 ... F7`).

---

## 3. Application Software Stack (`v2.0.0.16`)

Built as bare-metal embedded **C++** (ARM Compiler / `libc++`, RTTI enabled). At startup, ARM scatter-loading (`0x60086CE8`, 6 entries) relocates hot DSP code to ITCM, UI/control code + vtables to OCRAM, and `__decompress1` LZ77/RLE-unpacks initialized data into DTCM and OCRAM:

| Runtime Segment | Flash Source | Runtime Address | Size | Loader |
| :--- | :--- | :--- | :--- | :--- |
| `.itcm` | `0x60087010` | `0x00000400–0x00030024` | 195,620 B | Raw copy |
| `.dtcm_data` | `0x600B7000` | `0x20000000–0x20002800` | 10,240 B | `__decompress1` (`302 B → 10,240 B`) |
| `.ocram_2` | `0x600B7800` | `0x20200000–0x202463C0` | 287,680 B | Raw copy |
| `.ocram_3` | `0x600FDBC0` | `0x202463C0–0x20251590` | 45,520 B | `__decompress1` (`363 B → 45,520 B`) |
| `.dtcm_bss` | — | `0x20002800–0x20029964` | 160,100 B | Zero-init |
| `.ocram_bss` | — | `0x20251590–0x202517E0` | 592 B | Zero-init |

### Core Application Subsystems
* **Audio & DSP Engine:** Fixed-point C++ DSP blocks (`CFixedPointBlock`, `CFixedPointBlock1Coeff`, `CFixedPointLevel`, `CFixedPointMixer<3>`, `CFixedPointStereoLooper`). Supports 4 modes (`SINGLE`, `MULTI`, `SYNC`, `SONG`), dual stereo tracks (`LoopA` / `LoopB`), `UNDO`, `CLEAR` / `CLEAR ALL`, `MUTE`, `SOLO`, `REVERSE`, `1/2 SPEED`, `FADE IN/OUT` (`FADETIME`), configurable `LOGIC` (`R>D>P` / `R>P>D`), and `OUTPUT` routing (`MONO` / `STEREO` / `SPLIT`).
* **UI Framework (`Rane::gl`):** Lightweight custom C++ GUI library (`CScreen`, `CCanvas`, `CWidget`, `CProgressBar`, `CBitmap`, Roboto font, ~30 uncompressed RGBA PNG icons from `14×14` up to `160×128` authored in GIMP 2.10.34, plus an embedded 44.1 kHz WAV audio clip).
* **Page System:** `CPageSplash`, `CPagePerformance` (with `CBirdsEye`, `CPedal`, status icons), `CPageMenu`, `CPageIOProgress`, `CPageFormat`, `CPageLowPower`, `CPageError`, `CPageIOError`, and hidden **`CPageTest`** (SD + SDRAM hardware self-test).
* **Control & MIDI Layer:** Independently assignable `FS 1`, `FS 2`, and `ENC PUSH` per looper mode, external footswitches (`IDs 14/15`), USB-MIDI + DIN MIDI (`Note Off`, `Note On`, `Program Change`, `Clock/Start/Stop/SPP`, plus an unused `Control Change` stub), and SysEx `0x70`/`0x72`/`0x73` handlers.
* **Storage & Settings:** FAT32 driver over internal SD (`sdisk`) + `USBD_MSC`. Settings serialized as JSON (`/.settings.json` and per-slot `/%03u/.settings.json`) via `ArduinoJson::StaticJsonBuffer<2048>`.
