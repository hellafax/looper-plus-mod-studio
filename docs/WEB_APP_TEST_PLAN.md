# Sheeran Looper+ Mod Studio — Executable Web App Test Plan

This test plan is designed so an AI agent (**Antigravity**) or developer can automatically verify **every UI flow, safety interlock, protocol frame, and error path** of [`index.html`](../index.html) (**Sheeran Looper+ Mod Studio v2.0**) without needing a physical pedal connected—followed by a short real-hardware smoke test.

---

## 1. Execution Layers

| Suite | Runner | Hardware Needed? | What It Validates |
| :--- | :--- | :---: | :--- |
| **Suite A: Unit & Binary Sync** | `python3 tests/verify_repo.py` (Python + Capstone + Node.js) | No | Zero proprietary binaries, Capstone zero-gap Thumb-2 disassembly, byte-for-byte sync with `index.html`, JS syntax, 7-bit SysEx round-trip (`len 1..200`), `pctToMidi`, synthetic `.rbin` round-trip. |
| **Suite B: Automated Browser & Mocked-Pedal E2E** | Antigravity Browser Subagent / Playwright / Chrome DevTools against `http://127.0.0.1:8080/index.html` with injected **Virtual Sheeran Looper+ MIDI Mock** | No | All 16 interactive test cases below: Simple Wizard, Advanced Studio, disclaimer interlocks, stock/bad file validation, App vs. Bootloader Dry-Run Probe, full `0xC5→0xC6→0xC8→0xC1` flash simulation, chunk retry/abort, 1-click stock restore, CC throttling, and USB-disconnect resilience. |
| **Suite C: Real-Hardware Smoke Test** | Human + Physical Sheeran Looper+ (`v2.0.0.16`, 9V DC wall power) | Yes | Final confirmation on real hardware after any firmware blob or SysEx engine change. |

---

## 2. Virtual Sheeran Looper+ Mock Spec (For Suite B)

Before clicking **Connect & Check Pedal** in Suite B, Antigravity injects a small `navigator.requestMIDIAccess` mock via `page.addInitScript` / DevTools console that emulates:
* **Ports:** 1 connected `MIDIInput` + 1 connected `MIDIOutput` named `"Sheeran Looper +"`.
* **Mode Switch:** `mock.mode = 'app' | 'bootloader'`
  * On `F0 00 00 17 70 F7`: replies `F0 00 00 17 71 <7-bit-packed 68B>` with `peripheralId = 0x0763001E`, `bootVer = 0x01010017`, `appVer = (mode === 'app' ? 0x02000010 : 0)`, `serialNum = 1258804901`, `model = "Sheeran Looper +"`.
  * On `F0 00 00 17 73 ... F7`:
    * If `mode === 'app'`: records `mock.unexpectedAppReboot = true` (used to fail TC-07 if Dry-Run Probe ever sends `0xC2` in App Mode!).
    * If `mode === 'bootloader'`: unpacks 7-bit payload, verifies `(peripheralId, serialNum)`, and handles `0xC2` (`→ [0x84, 2]`), `0xC4(0/1)` (`→ [0x83, 24B]`), `0xC5` (`→ [0x81]`, captures header & asserts `regionIndex === 1 && baseAddr >= 0x60045000`), `0xC6` (`→ [0x81, chunkCrc32]` or injects 1× NACK/bad CRC when `mock.faultInject` is set), `0xC8(1)` (`→ [0x81, totalCrc32]`), `0xC1` (records `rebootSent = true`), and `0xC0` (records `cancelSent = true`).
* **Fault Injection Flags:** `mock.failNextChunkOnce`, `mock.failNextChunkAlways`, `mock.triggerDisconnect()`.

---

## 3. Executable Test Cases (TC-01 to TC-16)

### Group 1 — UI Rendering, Branding & Interlocks

| ID | Test Case | Steps | Expected Pass Criteria |
| :---: | :--- | :--- | :--- |
| **TC-01** | **Initial Load & Mode Switch** | Open `http://127.0.0.1:8080/index.html`. Inspect console, header, and toggle `Simple Wizard` ↔ `Advanced Studio`. | Zero console errors; header shows `Sheeran Looper+ Mod Studio` + `v2.0`; zero occurrences of `"WebMIDI"` in visible DOM; Simple Wizard visible by default; Advanced Studio toggles cleanly. |
| **TC-02** | **Safety Disclaimer Interlock** | Leave risk checkbox unchecked. Connect & probe in Bootloader mode + load valid stock file. | `Install Loop Volume Mod`, `Restore 100% Factory Original`, `Flash Patched Region 1`, and `1-Click Restore Stock Region 1` ALL remain `disabled` until `#chkAcceptRisk` is checked. |
| **TC-06** | **Copy Windows Folder Path** | In Simple Wizard Step 2, click `Copy Windows Folder Path`. | Clipboard receives `C:\Program Files (x86)\Sheeran\Looper + Firmware Updater\` and button text confirms `"Copied!"`. |

### Group 2 — Stock Firmware Loader & Integrity Validation

| ID | Test Case | Steps | Expected Pass Criteria |
| :---: | :--- | :--- | :--- |
| **TC-03** | **Valid Stock Firmware Load** | Load stock `v2.0.0.16` `UpdateImage.rbin` (or synthetic valid v2.0.0.16 test fixture with matching CRCs/hook bytes). | Badge turns green (`Stock v2.0.0.16 Verified`); Region 0 marked `Untouched`; Region 1 shows `v2.0.0.16`, `757,040 B`, `CRC 0xC2595026`; Download buttons unlock. |
| **TC-04** | **Corrupted / Wrong-Version Rejection** | Load (a) random 1 KB file, (b) `.rbin` with flipped CRC byte, (c) `.rbin` with 1 modified byte at `FUN_2023f1c8` (`0xB19C8`), (d) `.rbin` with non-zero byte in cave (`0x71C34`). | Badge turns red (`Load Error` or `Version Mismatch`); exact mismatch reason logged; ALL Flash & Download buttons remain locked. |
| **TC-05** | **Embedded `!Rbn` Auto-Scanner** | Prepend 512 bytes of non-`!Rbn` header padding before a valid `UpdateImage.rbin` and load it. | `findRbinOffset()` locates the embedded `!Rbn` container and verifies Region 1 cleanly. |

### Group 3 — Read-Only Dry-Run Probe & Mode Detection

| ID | Test Case | Steps | Expected Pass Criteria |
| :---: | :--- | :--- | :--- |
| **TC-07** | **Dry-Run Probe in App Mode (No Reboot Trap)** | Set `mock.mode = 'app'`. Click `Connect & Check Pedal` (or `Run Read-Only Dry-Run Probe`). | Displays `App Mode v2.0.0.16` and model/serial; **`mock.unexpectedAppReboot === false`** (zero `0x73`/`0xC2` frames sent); Flash buttons remain locked. |
| **TC-08** | **Dry-Run Probe in Bootloader `UPDATE MODE`** | Set `mock.mode = 'bootloader'`. Click `Connect & Check Pedal`. | Sends `0x70`, `0xC2`, `0xC4(0)`, `0xC4(1)`; displays `UPDATE MODE (Ready)`, Region 0 `v1.1.0.23`, Region 1 `v2.0.0.16`; unlocks Flash/Restore (once disclaimer & file are ready) and `Exit Update Mode`. |

### Group 4 — Configuration Builder & Patch Integrity

| ID | Test Case | Steps | Expected Pass Criteria |
| :---: | :--- | :--- | :--- |
| **TC-09** | **Progressive Stages & Live Config** | Switch across `Stage 0`, `Stage 1A`, `Stage 1B`, `Final Release Preset`. Toggle CC checkboxes, change Knob Turn Speed (`1..16`), Startup Volume (`0..100%`), Banner Timeout (`1..10s`). | Stage 1A disables encoder inputs and omits vtable/tick hooks; Knob Speed displays accurate click/percentage math; Startup Volume maps `0%→0`, `50%→64`, `100%→127`; Technical Details updates `PATCH_CFG` hex and Region 1 CRC-32 live. |
| **TC-10** | **Generated `.rbin` Verification** | Click `Download Patched .rbin` for Stage 1A and Stage 1B, and `Download Stock .rbin`. Inspect outputs with `tools/rbin_tool.py inspect` + Capstone. | All 3 files contain **Region 1 ONLY** (Region 0 absent); `rbin_tool.py inspect` reports `CRC OK`; Stock Region-1 matches original Region-1 slice byte-for-byte; Stage 1A leaves `0x202446A0`/`0x2021A7E0` untouched; Stage 1B patches all 4 hook sites cleanly. |

### Group 5 — Flashing, Recovery, Resilience & Live MIDI Tester

| ID | Test Case | Steps | Expected Pass Criteria |
| :---: | :--- | :--- | :--- |
| **TC-11** | **Full Mocked Flash (Happy Path)** | In Simple Wizard (with `mock.mode = 'bootloader'`, disclaimer checked, stock file loaded), click `Install Loop Volume Mod` → confirm dialog. | `0xC5` header strictly targets `regionIndex = 1, baseAddr = 0x60045000`; all 128-byte `0xC6` chunks ACK'd; `0xC8(1)` CRC matches; progress hits `100%`; green `#wizDoneBox` (`All Done!`) becomes visible **before** `0xC1` reboot is sent. |
| **TC-12** | **Chunk Retry, Hard Failure & User Abort** | (a) Set `mock.failNextChunkOnce = true` during flash; (b) set `mock.failNextChunkAlways = true`; (c) click `Abort Transfer` mid-flash. | (a) Retries automatically and completes 100%; (b) Fails cleanly after 3 retries without sending `0xC8`/`0xC1` and re-enables buttons; (c) Sends `0xC0` Cancel and stops cleanly. |
| **TC-13** | **1-Click Stock Recovery** | Click `Restore 100% Factory Original` → confirm dialog. | Streams untouched stock Region 1 payload (`CRC 0xC2595026`), verifies via `0xC8(1)`, sends `0xC1`. |
| **TC-14** | **Disconnect & Exit Update Mode** | Click `Disconnect` in Advanced Studio; reconnect in Bootloader mode and click `Exit Update Mode`. | `Disconnect` clears active ports and disables Probe/Flash; `Exit Update Mode` sends `0xC1` with zero `0xC5`/`0xC6` writes. |
| **TC-15** | **Live MIDI CC Faders & Throttling** | Connect in App Mode, switch to Advanced Studio Section 5, rapidly sweep `Both Loops`, `Track A`, and `Track B` sliders on Channel 3. | Sends `[0xB2, cc, val]` messages; 25 ms throttle prevents event flooding; duplicate values are deduplicated; disabled CCs (`255`) send nothing. |
| **TC-16** | **Windows USB-Disconnect Resilience** | While connected, invoke `mock.triggerDisconnect()`. | No infinite `onstatechange` loop, no uncaught exception, native `.close()` is NOT called on the disconnected port, badge updates to `Pedal Rebooted`, and UI stays responsive. |

---

## 4. Suite C — Real-Hardware Smoke Checklist (Final Gate)

Run once on a physical **Sheeran Looper+** (`v2.0.0.16`, 9V DC wall power, Edge/Chrome) after any firmware-blob or SysEx protocol change:
1. Boot into `UPDATE MODE` (`Dial + FS1 + FS2` on power-on) → **Connect & Check Pedal** shows `UPDATE MODE (Ready)` and exact stock CRCs.
2. Flash **Final Release Preset** → progress reaches `100%`, green `"All Done!"` banner appears, pedal reboots cleanly.
3. Record a loop → turn **360° knob** on Play Screen → recorded loop volume scales `0%–100%`, live guitar/mic stays `100%`, `"LOOP VOL XX%"` stays solid for 2 seconds then auto-hides.
4. Drag **Live Loop Volume Tester** faders (with `MIDI > SOURCE = USB`, `EXT CTRL = ON`) → smooth click-free volume sweep.
5. Re-enter `UPDATE MODE` → run **Restore 100% Factory Original** → confirm stock behavior returns cleanly.

---

## 5. Prompt to Have Antigravity Execute This Test Plan

Copy-paste this prompt into Antigravity anytime you want an automated full-regression run:

> ```text
> Execute docs/WEB_APP_TEST_PLAN.md on index.html:
> 1. Run Suite A (`python3 tests/verify_repo.py`).
> 2. Run Suite B (TC-01 through TC-16) using a local no-cache HTTP server on 127.0.0.1:8080 and an injected Virtual Sheeran Looper+ browser MIDI mock (test both App Mode and Bootloader Mode, fault injection, abort, and USB disconnect).
> 3. Stop the local HTTP server when finished and report a pass/fail table for TC-01 through TC-16 with any console errors or regressions found.
> ```
