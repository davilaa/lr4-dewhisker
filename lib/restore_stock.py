#!/usr/bin/env python3
"""
Attempt to restore the Litter-Robot 4's ESP32 to STOCK firmware, over WiFi, by
pushing a genuine stock ESP image through ESPHome's own OTA.

READ docs/REVERT.md FIRST. In short:
  * This writes the stock image into the ESP's *inactive* A/B slot and reboots
    into it. Your current ESPHome stays in the OTHER slot.
  * It only boots into stock if the image MATCHES your unit. A wrong or older
    version usually fails to boot, and the ESP32 bootloader then rolls back to
    ESPHome (which comes up in its WiFi-setup hotspot). That is the SAFE failure
    mode -- the unit is not bricked -- but you are still on ESPHome.
  * You must supply a real stock ESP app image (an "..._OTA.bin", first byte
    0xE9). This tool does not ship one.

Needs the ESPHome uploader:  pip install esphome

Usage:
  restore_stock.py --host <robot-ip> --password <ota-password> --fw ESP_x_x_xx_OTA.bin
"""
import argparse
from pathlib import Path

from esphome import espota2


def main():
    ap = argparse.ArgumentParser(description="Push a stock ESP image to the robot over ESPHome OTA.")
    ap.add_argument("--host", required=True, help="robot IP (must be reachable, i.e. on WiFi)")
    ap.add_argument("--port", type=int, default=3232)
    ap.add_argument("--password", required=True, help="the ESPHome ota: password")
    ap.add_argument("--fw", required=True, help="stock ESP app image (..._OTA.bin, magic 0xE9)")
    a = ap.parse_args()

    fw = Path(a.fw)
    first = fw.open("rb").read(1)
    if first != b"\xe9":
        raise SystemExit(f"{fw} does not look like an ESP app image "
                         f"(first byte {first!r}, expected 0xE9)")

    print(f"pushing {fw.name} ({fw.stat().st_size} bytes) -> {a.host}:{a.port} (app slot)")
    rc, info = espota2.run_ota(a.host, a.port, a.password, fw, ota_type=0,
                               plaintext_fallback=True, allow_plaintext_upload=True)
    print("result rc =", rc, info)
    if rc == 0:
        print("Image written; the robot is rebooting.")
        print("If it does NOT come back as stock, it rolled back to ESPHome and is")
        print("waiting in its WiFi-setup hotspot -- recover it per docs/REVERT.md.")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
