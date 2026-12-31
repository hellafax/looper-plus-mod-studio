# Sheeran Looper+ Loop Volume Mod — Easy Setup Guide

Welcome! This guide walks you through adding **independent loop playback volume** to your **Sheeran Looper+** pedal—no coding, no special tools, and no opening the pedal required.

Once installed, turning the **main round dial (360° knob)** while on the normal Play Screen smoothly turns your recorded loops up or down from **0% to 100%** while your live guitar or microphone stays at full volume!

---

## ⚠️ Before You Start (Important!)

* **Unofficial Mod:** This is a free community project, **not** made or endorsed by Sheeran Loopers / inMusic Brands. It comes with **no warranty**—use at your own risk.
* **Built-in Safety Net:** This tool **never** touches your pedal's built-in recovery system (`UPDATE MODE`). If you ever want to go back to 100% factory stock, you can undo it in about 30 seconds.
* **Reliable Power:** Use a **9V DC wall power supply** or **fresh AA batteries** while updating so power doesn't drop mid-flash (entering `UPDATE MODE` itself works even without wall power connected).

---

## What You Need

1. Your **Sheeran Looper+** pedal (already updated to official firmware **`v2.0.0.16`**).
2. Reliable power for the pedal (**9V DC wall power supply** recommended, or fresh AA batteries).
3. A **USB cable** plugged directly into your computer (avoid loose USB hubs).
4. **Microsoft Edge** or **Google Chrome** on Windows, Mac, or Linux. *(Safari and Firefox do not support USB-MIDI.)*
5. Your original stock **`UpdateImage.rbin`** file from the official Sheeran updater:
   * **On Windows:** If you have already installed the official Sheeran Looper+ Firmware Updater, the file is already on your computer at:
     ```text
     C:\Program Files (x86)\Sheeran\Looper + Firmware Updater\UpdateImage.rbin
     ```
   * **On Mac:** Right-click **`Sheeran Looper+ Firmware Updater.app`** → click **Show Package Contents** → open **`Contents`** → **`Resources`** → find **`UpdateImage.rbin`**.

---

## Step 1: Put Your Pedal Into `UPDATE MODE`

1. **Plug in 9V wall power** *(recommended over AA batteries for a reliable update)* and make sure the pedal is **turned OFF**.
2. **Connect USB** between the pedal and your computer.
3. **Hold all 3 controls below** while pressing the **Power button ON**:
   * **`Plug in 9V Wall Power`** → **`Press Round Dial`** + **`Left Footswitch`** + **`Right Footswitch`** → **`Power ON (UPDATE MODE)`**
4. **Let go** as soon as the pedal's screen says **`UPDATE MODE`**!

> **⚠️ Caution:** Hold all three—do **not** hold only the **Round Dial + Right Footswitch** (that opens the pedal's Factory Reformat screen; if you ever see that by mistake, just power off and try again).

---

## Step 2: Open the Mod Studio & Connect

1. Open **[Sheeran Looper+ Mod Studio](https://hellafax.github.io/looper-plus-mod-studio/)** in **Edge** or **Chrome** *(no downloads or installs needed—everything runs locally in your browser)*.
2. Read the yellow notice at the top and check **"I understand..."**.
3. Under **1. Connect Pedal**, click **Connect USB-MIDI** and click **Allow** if your browser asks for MIDI device permission.
4. Click **Run Read-Only Dry-Run Probe**.
   * You should see a green **`UPDATE MODE (Ready)`** badge and your pedal's serial number. *(This step only checks the connection—it does not change anything on your pedal.)*

---

## Step 3: Load Stock File & Install

1. Under **2. Load Your Stock Firmware**, click the dashed box and select your **`UpdateImage.rbin`** file (see *"What You Need"* above for the exact folder).
   * Wait for the green **`Stock v2.0.0.16 Verified`** badge.
2. Choose what turning the **Round Dial** controls on the Play Screen:
   * **Both Loops Together (Default):** Adjusts Track A and Track B together (`"LOOP VOL XX%"`).
   * **Active Track Only (Track A or B):** Adjusts only whichever track is currently selected (`"TRK A XX%"` / `"TRK B XX%"`) so you can balance Track A vs. Track B directly on the pedal.
3. Click **Install Loop Volume Mod** (or **Flash Patched Region 1 via USB-MIDI** in Advanced Studio) and confirm **OK**.
4. Wait ~15–20 seconds while the progress bar reaches **100%**.
5. When it reaches **100%**, the page automatically switches to the green **Flash 100% Complete & Verified!** screen (cleanly unloading browser USB-MIDI so Chrome/Edge stays responsive). Simply **power-cycle your pedal (turn OFF, then back ON)** to boot into normal Play Mode!
   * *(On macOS/Linux, auto-reboot is enabled by default; on Windows, manual power-cycle is the default so you never hit Windows' legacy USB-MIDI driver freeze.)*

---

## Step 4: Try It Out!

1. Plug in your guitar or mic and headphones/amp.
2. Record a quick loop as usual.
3. While the loop is playing, **turn the Round Dial** left or right:
   * Your **recorded loop** smoothly gets quieter or louder (or just **Track A** / **Track B** if you chose Active Track mode!).
   * Your **live guitar/mic** stays at 100% volume!
   * **`LOOP VOL XX%`** (or **`TRK A XX%`** / **`TRK B XX%`**) pops up on the screen and neatly disappears after 2 seconds.
4. Everything else works just like factory stock (press the **Round Dial** for your normal shortcut, or hold it to open the Menu).

---

## How to Undo (Go Back to 100% Factory Stock)

You can return your pedal to completely unmodified factory firmware anytime:

* **Option A (In Mod Studio):** Put the pedal in **`UPDATE MODE`** (Step 1), connect & probe (Step 2), load your `UpdateImage.rbin`, and click the red **1-Click Restore Stock Region 1** button under **4. Failsafe & Stock Recovery**.
* **Option B (Official Updater):** Put the pedal in **`UPDATE MODE`** and simply run the official **Sheeran Looper+ Firmware Updater** app from Sheeran Loopers.

---

## External MIDI Control Reference (Mod CCs + Stock MIDI Commands)

To control the pedal over USB-MIDI or 1/8" TRS-MIDI (`Type A`), hold the **Round Dial** to open **Menu → MIDI** and set **`SOURCE`** (`USB` or `1/8"`), **`CHANNEL`** (`OMNI` or `1–16`), and **`EXT CTRL = ON`**.

### 1. MIDI CC Volume Commands *(Added by Sheeran Looper+ Mod Studio)*
*(Stock firmware has **zero** MIDI CC support. You can customize or disable any of these CC numbers in **Advanced Studio** before flashing.)*

| Default CC | Value Range | What It Controls |
| :---: | :---: | :--- |
| **`CC 7`** | `0–127` (`0%–100%`) | **Both Loops Volume** (Track A + Track B together; live guitar/mic stays at 100%) |
| **`CC 20`** | `0–127` (`0%–100%`) | **Track A Volume Only** (independent playback volume) |
| **`CC 21`** | `0–127` (`0%–100%`) | **Track B Volume Only** (independent playback volume) |

### 2. Built-In Stock MIDI Note On Commands *(24 Actions)*

| MIDI Note # | Action | MIDI Note # | Action |
| :---: | :--- | :---: | :--- |
| **`7`** | Stop Pedal | **`68`** | Solo Track B |
| **`8`** | Stop B Pedal *(Sync / Song Mode)* | **`69`** | Solo Current Track |
| **`11`** | Record + Play Pedal | **`70`** | Mute Track A |
| **`12`** | Record + Play B Pedal *(Sync / Song Mode)* | **`71`** | Mute Track B |
| **`17`** | 1/2 Speed | **`72`** | Mute Current Track |
| **`29`** | Reverse | **`73`** | Mode: Single |
| **`34`** | Fade In / Out | **`74`** | Mode: Multi |
| **`45`** | Undo / Redo | **`75`** | Mode: Sync |
| **`49`** | Clear | **`76`** | Mode: Song |
| **`65`** | Load Next Loop Slot | **`77`** | Change Track Focus (A ↔ B) |
| **`66`** | Load Previous Loop Slot | **`78`** | Select Track A |
| **`67`** | Solo Track A | **`79`** | Select Track B |

### 3. Built-In Stock Program Change & MIDI Clock
* **Program Change (`PC 0–127`, Bank MSB `000` / LSB `000`):** Loads saved Loop Slot `0–127` (empty slots are ignored).
* **MIDI Clock (`Menu → MIDI → CLOCK = ON`):** Syncs to incoming MIDI Clock (`0xF8`), Start (`0xFA`), Stop (`0xFC`), and Song Position Pointer (`0xF2`).

---

## Quick Troubleshooting

* **"Connect USB-MIDI" doesn't show my pedal:** Make sure you are using **Edge** or **Chrome** (not Safari/Firefox), and try unplugging/replugging the USB cable.
* **Pedal stays in `UPDATE MODE` after hitting 100% (Windows):** This is expected! On Windows, Mod Studio automatically unloads USB-MIDI before rebooting so Chrome/Edge never freezes—just turn your pedal **OFF** and back **ON** to boot into normal Play Mode. *(If you manually enable "Auto-reboot pedal after flash" in Advanced Studio on Windows and your browser freezes, simply end the browser task or close the tab—your pedal update is unaffected.)*
* **MIDI volume faders don't affect the pedal:** On the pedal's Menu, check **`MIDI → SOURCE = USB`** and **`EXT CTRL = ON`**, or re-flash with **"Listen to All MIDI Channels & Ports"** checked.
