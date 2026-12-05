# How it works

## Background

The Litter-Robot 4 has two brains:

- a **mainboard microcontroller** that runs the motors, the weight scale, the
  laser and all the safety logic, and
- an **ESP32** that is essentially just a WiFi-to-serial bridge: it talks to the
  cloud and relays commands to the mainboard over a serial link.

De-clouding the robot means replacing only the ESP32's software (with ESPHome).
The mainboard is left alone, so the robot physically behaves exactly as before.

## The stock update path

The stock ESP32 firmware updates itself using a jobs-over-messaging pattern: it
connects to a broker, asks "is there a job for me?", and if the server returns a
job whose document contains a firmware URL, it downloads that URL over HTTPS and
writes it to its own spare firmware slot (a standard ESP "A/B" update). There is
no secure-boot signing check, so a community image boots fine.

Two things make this reachable without any wires:

1. **Re-provisioning.** Over Bluetooth, the robot can be told which broker to
   use and which certificate authority (CA) to trust. Point both at your own
   computer and the robot will happily connect to you instead of the cloud. This
   is what the `whiskerless provision` step does.

2. **The update job.** Once the robot is talking to your broker, answer its
   job query with a job document that points at your local firmware image. The
   robot downloads and self-installs it.

## The job document

The one detail that matters: the firmware URL has to go under the key
**`firmware`** in the job document:

```json
{ "firmware": "https://<your-ip>/fw.bin", "type": "full", "version": "1.3.99" }
```

That key is the one the stock update handler reads and passes to its HTTPS
updater, which writes the ESP32's own firmware slot. (This was determined by
disassembling the stock image and following where each job-document field is
used.) The robot also exposes other URL-shaped fields that are **not** used
here — those are relayed to the mainboard/peripheral controllers over serial and
have nothing to do with the ESP32, so this tool never sets them. Sending an
ESP image to one of those would be a mistake; keeping the document to exactly
the three keys above means only the WiFi chip is ever written.

## What this tool runs

1. `lib/certs.sh` — generate a throwaway CA + server certificate (SAN = your IP).
2. `lib/broker.py` — start a local MQTT broker (TLS) using those certs.
3. `whiskerless provision` — over Bluetooth, set the robot's broker + trusted CA
   to yours and give it your WiFi credentials.
4. `lib/ota_flash.py` — serve the firmware over HTTPS and answer the robot's job
   query with the document above; wait for the robot to report success.

`lib/selftest.py` runs steps 1, 2 and 4 against a simulated robot so the whole
delivery pipeline can be verified with no hardware.
