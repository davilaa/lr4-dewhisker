# lr4-esp32-dewhisker — flash ESPHome onto the Litter-Robot 4's **ESP32**, over WiFi

Turn a **Whisker Litter-Robot 4** into a fully **local** smart device. This tool
replaces the firmware on the robot's **ESP32** WiFi chip with the community
[ESPHome](https://esphome.io) firmware, so it talks only to your own network /
[Home Assistant](https://www.home-assistant.io) — **no manufacturer cloud, no
account, no internet required.**

> ### This is not the same as the other "dewhisker"
>
> Other un-cloud / "dewhisker" tools (such as `whiskerless`, which this project
> uses for one step) **do not change the firmware.** They re-point the **stock
> Whisker firmware** at a local MQTT broker instead of Whisker's cloud. The chip
> keeps running Whisker's own software and speaking Whisker's protocol — it's
> just pointed at your server.
>
> **This tool actually overwrites the ESP32's firmware.** It wipes Whisker's
> software off the chip and installs open-source **ESPHome** in its place, so the
> Whisker stack is *gone* and the chip natively speaks the ESPHome / Home
> Assistant protocol. And it performs that firmware flash **entirely over WiFi** —
> every other way of replacing this firmware needs a wired ESP-Prog adapter and
> soldering to the board. No wires, no soldering here.
>
> In short: **re-pointing the cloud (others) vs. replacing the firmware (this).**

It does the whole thing **over WiFi, in one command.** No opening the unit, no
wires, no soldering.

> Only the robot's small WiFi chip (an ESP32) is reflashed. The board that runs
> the motors, the weight scale and the safety sensors is **never touched**, so
> the robot keeps working exactly as before — it just answers to you instead of
> the cloud.

---

## What you need

1. The Litter-Robot 4, plugged in and within Bluetooth range (same room).
2. A computer running **Linux** (easiest) or **macOS**, with **Bluetooth**, on the
   **same WiFi** you want the robot to use.
3. Your **WiFi name and password**.

That's it.

## Install (one time)

```bash
git clone https://github.com/davilaa/lr4-dewhisker.git
cd lr4-dewhisker
./setup.sh
```

## Run it

Put the robot into its Bluetooth/pairing setup mode (the same mode you'd use to
add it in the Whisker app — hold the reset/WiFi button until it's discoverable),
then:

```bash
sudo ./dewhisker
```

It will ask for your WiFi name and password, then do everything:

1. creates its own local security certificates,
2. starts a local message broker,
3. points the robot at your computer over Bluetooth,
4. hands the robot the new firmware through the robot's **own** update feature,
5. the robot downloads it, reboots, and comes back on your WiFi running ESPHome.

When it's done you'll see a **SUCCESS** message. The robot then shows up on your
network as `litter-robot4-xxxxxx.local`.

## Add it to Home Assistant

Settings → **Devices & Services** → **ESPHome** → enter `litter-robot4-xxxxxx.local`
(or the robot's IP) and port `6053`. You get status, litter level, clean/empty
buttons, sleep schedule, per-cat weight tracking, and more.

---

## Is this safe / can I undo it?

- **Safe:** only the WiFi chip's software changes. The mechanical controller and
  all its safety logic are separate and untouched.
- **Undo:** see [docs/REVERT.md](docs/REVERT.md). A WiFi restore-to-stock is
  possible (`lib/restore_stock.py`) but **not guaranteed** — if the stock image
  doesn't match your unit it won't boot and the ESP32 safely rolls back to
  ESPHome. The guide covers that and how to recover.

## How it works

The stock firmware already knows how to update itself: it asks a server for an
update job and, if offered one, downloads and installs it. This tool simply
becomes that server on your own network and offers the robot the ESPHome image.
The full technical write-up (including how the update format was identified) is
in [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md).

## Good to know

- **Bluetooth range matters** — run it near the robot.
- **First flash is over WiFi** (this tool). After that, further updates can be
  done the normal ESPHome way (`:3232` OTA or the web UI).
- **Mainboard firmware is not changed** — only the ESP32 WiFi module.
- The firmware-delivery pipeline ships with an offline self-test
  (`PYTHONPATH=lib ./.venv/bin/python lib/selftest.py`) that exercises the broker,
  the update handshake and the encrypted download without any hardware.

## Known issues

- The Bluetooth step currently targets the Litter-Robot 4. Other Whisker models
  are not covered.
- If the robot doesn't check in within the timeout, nothing on the mainboard was
  changed; power-cycle the robot and re-run.

## Credits & license

This tool is MIT-licensed (see [LICENSE](LICENSE)). It stands on the shoulders of
the projects listed in [NOTICE](NOTICE) — especially **whiskerless** (the
Bluetooth re-provisioning) and **esphome-litter-robot** (the ESPHome firmware).
