# Reverting / restoring to stock

## Honest summary first

Restoring to stock **over WiFi is possible but not guaranteed, and not risk-free.**
It only truly boots back into stock if you feed it a stock image that matches
your unit. If it doesn't match, the image won't boot and the ESP32 quietly rolls
back to ESPHome. Your litter box keeps working either way (the mechanical board
is never touched), but do not expect a clean one-click return to stock.

Nothing physical is ever changed by any of this, so there's no hardware trace —
it's all software.

## What's actually on the chip

The ESP32 has **two app slots (A/B)** plus the stock bootloader and partition
table, which this project never modifies. ESPHome lives in one slot; the other
slot holds whatever app was there before. Flashing always writes the *inactive*
slot and then boots it — if that new image fails to start, the bootloader falls
back to the slot that was working. That A/B design is your safety net.

## Restoring to stock over WiFi

You need:
- the robot reachable on WiFi (running ESPHome),
- the ESPHome `ota:` password (the project default is `Wh1sk3rM30wM30w`),
- a **genuine stock ESP app image that matches your unit** — an `..._OTA.bin`
  whose first byte is `0xE9`. This repo does **not** ship one.
- the ESPHome uploader: `pip install esphome`

Then:

```bash
python lib/restore_stock.py --host <robot-ip> --password <ota-password> --fw ESP_x_x_xx_OTA.bin
```

This writes the stock image into the ESP's inactive slot and reboots into it.

## If it doesn't boot into stock ("it didn't the first time")

This is the common outcome if the image doesn't exactly match your unit — and
it's the **safe** one. The stock image fails to boot, the ESP32 rolls back to
ESPHome, and the robot comes up in its **ESPHome WiFi-setup hotspot** instead of
on your network. It is **not bricked.** Get it back like this:

1. On a phone, join the WiFi network named after the device —
   **`litter-robot4-xxxxxx`** — password = your ESPHome `ap:` password
   (project default `Wh1sk3rM30wM30w`).
2. A setup page should open automatically; if not, browse to **`http://192.168.4.1`**.
3. Choose your home WiFi, enter its password, and save.
4. The robot rejoins your network on ESPHome. Find its IP (your router / UniFi
   client list, or `litter-robot4-xxxxxx.local`).
5. Optional but recommended — re-flash the known-good ESPHome image so the active
   slot is clean and a future reboot can't retry the failed stock slot:

   ```bash
   python lib/restore_stock.py --host <robot-ip> --password <ota-password> \
       --fw firmware/LR4_ESPHome_2026.11.0.ota
   ```
   (The same OTA push works for any app image — ESPHome or stock.)

## Removing it from Home Assistant

This changes only Home Assistant, not the robot:
Settings → Devices & Services → ESPHome → the Litter-Robot entry → **Delete**.

## A guaranteed, full return to stock

A guaranteed return to fully stock firmware is beyond what this over-WiFi tool
does; it's covered by the upstream
[esphome-litter-robot](https://codeberg.org/Joseph-DiGiovanni/esphome-litter-robot)
project's own documentation. Realistically, if ESPHome is working for you, the
better path is usually to stay on it.
