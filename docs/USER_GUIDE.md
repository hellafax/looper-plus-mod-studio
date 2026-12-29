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

1. **Turn the pedal completely OFF** (using the power button or unplugging power).
2. Connect the **USB cable** between the pedal and your computer *(9V wall power or fresh AA batteries recommended before flashing)*.
3. Press and **hold all three** of these controls at the same time:
   * **Press down on the round 360° dial**
   * **Left Footswitch (FS 1)**
   * **Right Footswitch (FS 2)**
4. While still holding all three, **turn the pedal ON** (via the power button or plugging in power).
5. Once the pedal's screen says **`UPDATE MODE`**, let go!

> **⚠️ Caution:** Make sure you hold **both** footswitches + the dial. Holding *only* the dial + the Right Footswitch opens the pedal's Factory Reformat screen—if you ever see that by mistake, just unplug power and try again.

---

## Step 2: Open the Mod Studio & Connect

1. Open **Sheeran Looper+ Mod Studio** (`index.html` or the hosted web page) in **Edge** or **Chrome**.
2. Read the yellow notice at the top and check **"I understand..."**.
3. Under **1. Connect Pedal**, click **Connect USB-MIDI** and click **Allow** if your browser asks for MIDI device permission.
4. Click **Run Read-Only Dry-Run Probe**.
   * You should see a green **`UPDATE MODE (Ready)`** badge and your pedal's serial number. *(This step only checks the connection—it does not change anything on your pedal.)*

---

## Step 3: Load Stock File & Install

1. Under **2. Load Your Stock Firmware**, click the dashed box and select your **`UpdateImage.rbin`** file (see *"What You Need"* above for the exact folder).
   * Wait for the green **`Stock v2.0.0.16 Verified`** badge.
2. Under **3. Choose Stage & Customize Controls**, click **Final Release Preset**.
   * *(Optional)* Feel free to adjust **Knob Turn Speed**, **Startup Loop Volume (%)**, or **On-Screen Banner Auto-Hide**—the defaults work great for most players!
3. Click **Flash Patched Region 1 via USB-MIDI** and confirm **OK**.
4. Wait ~15–20 seconds while the progress bar reaches **100%**.
5. When it finishes, your pedal will **automatically restart** into normal Play Mode!
   * *(Windows 11 tip: Edge or Chrome may freeze the browser tab right after the pedal restarts—this is a harmless Windows USB quirk. Your pedal is finished and ready; just close the browser tab.)*

---

## Step 4: Try It Out!

1. Plug in your guitar or mic and headphones/amp.
2. Record a quick loop as usual.
3. While the loop is playing, **turn the round 360° dial** left or right:
   * Your **recorded loop** smoothly gets quieter or louder.
   * Your **live guitar/mic** stays at 100% volume!
   * **`LOOP VOL XX%`** pops up on the screen and neatly disappears after 2 seconds.
4. Everything else works just like factory stock (press the dial for your normal shortcut, or hold the dial to open the Menu).

---

## How to Undo (Go Back to 100% Factory Stock)

You can return your pedal to completely unmodified factory firmware anytime:

* **Option A (In Mod Studio):** Put the pedal in **`UPDATE MODE`** (Step 1), connect & probe (Step 2), load your `UpdateImage.rbin`, and click the red **1-Click Restore Stock Region 1** button under **4. Failsafe & Stock Recovery**.
* **Option B (Official Updater):** Put the pedal in **`UPDATE MODE`** and simply run the official **Sheeran Looper+ Firmware Updater** app from Sheeran Loopers.

---

## Quick Troubleshooting

* **"Connect USB-MIDI" doesn't show my pedal:** Make sure you are using **Edge** or **Chrome** (not Safari/Firefox), and try unplugging/replugging the USB cable.
* **Browser tab froze after flashing or rebooting (Windows 11):** Normal Windows USB-MIDI quirk—close the tab and open a fresh one. Your pedal is unaffected.
* **MIDI volume faders don't affect the pedal:** On the pedal's Menu, check **`MIDI → SOURCE = USB`** and **`EXT CTRL = ON`**, or re-flash with **"Listen to All MIDI Channels & Ports"** checked.
