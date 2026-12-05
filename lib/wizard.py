#!/usr/bin/env python3
"""
dewhisker -- one-command converter for the Litter-Robot 4.

Replaces the ESP32's stock firmware with community ESPHome, over WiFi, so the
robot runs on your local network with no manufacturer cloud. Runs every step for
you:

  1. generate a local CA + server certificate
  2. start a local MQTT broker (TLS)
  3. re-provision the robot onto that broker over BLE (whiskerless)
  4. deliver the ESPHome image through the robot's own update mechanism
  5. tell you how to add it to Home Assistant

This only reflashes the ESP32 (the WiFi module). The mainboard that runs the
motors, weight sensors and safety logic is never touched.
"""
import argparse
import getpass
import os
import shutil
import socket
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
VENV_BIN = os.path.dirname(sys.executable)
FW_DEFAULT = os.path.join(ROOT, "firmware", "LR4_ESPHome_2026.11.0.ota")

sys.path.insert(0, HERE)


def detect_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    finally:
        s.close()


def need(cmd, path=None):
    found = path if (path and os.path.exists(path)) else shutil.which(cmd)
    if not found:
        sys.exit(f"missing '{cmd}'. Run ./setup.sh first.")
    return found


def main():
    ap = argparse.ArgumentParser(description="Convert a Litter-Robot 4 to local ESPHome over WiFi.")
    ap.add_argument("--wifi-ssid")
    ap.add_argument("--wifi-pass")
    ap.add_argument("--serial", help="robot serial (optional; whiskerless can scan/prompt)")
    ap.add_argument("--host-ip", default=None, help="override auto-detected IP of this computer")
    ap.add_argument("--fw", default=FW_DEFAULT)
    ap.add_argument("--https-port", type=int, default=443)
    ap.add_argument("--broker-port", type=int, default=8883)
    ap.add_argument("--ble-mac", default=None, help="target robot BLE address directly")
    ap.add_argument("--skip-ble", action="store_true", help="robot is already on our broker")
    ap.add_argument("--yes", action="store_true")
    a = ap.parse_args()

    if hasattr(os, "geteuid") and os.geteuid() != 0:
        sys.exit("run with sudo (Bluetooth and port 443 both need root).")

    mosq = need("mosquitto")
    need("openssl")
    wl = need("whiskerless", os.path.join(VENV_BIN, "whiskerless"))
    if not os.path.exists(a.fw):
        sys.exit(f"firmware image not found: {a.fw}")

    ip = a.host_ip or detect_ip()
    workdir = "/tmp/dewhisker"
    os.makedirs(workdir, exist_ok=True)
    print(f"[*] this computer: {ip}")
    print(f"[*] firmware: {a.fw} ({os.path.getsize(a.fw)} bytes)")

    # 1. certificates
    subprocess.check_call(["bash", os.path.join(HERE, "certs.sh"), workdir, ip])
    ca = f"{workdir}/ca.crt"
    cert = f"{workdir}/server.crt"
    key = f"{workdir}/server.key"

    # 2. local broker
    import broker
    print("[*] starting local MQTT broker (TLS)...")
    bp = broker.start_mosquitto(workdir, a.broker_port)
    try:
        # 3. BLE re-provision
        if not a.skip_ble:
            ssid = a.wifi_ssid or input("WiFi network the robot should join: ").strip()
            wpass = a.wifi_pass or getpass.getpass("WiFi password: ")
            cmd = [wl, "provision", "--host-ip", ip, "--ca", ca,
                   "--wifi-ssid", ssid, "--wifi-pass", wpass]
            if a.serial:
                cmd += ["--serial", a.serial]
            if a.ble_mac:
                cmd += ["--address", a.ble_mac]
            if a.yes:
                cmd += ["--yes"]
            print("[*] Bluetooth: pointing the robot at this computer (follow any prompts on screen)...")
            subprocess.check_call(cmd)
            print("[*] robot re-provisioned; it will rejoin WiFi and connect here shortly.")

        # 4. deliver firmware via the robot's own update mechanism
        print("[*] waiting for the robot, then delivering ESPHome...")
        ota = [sys.executable, os.path.join(HERE, "ota_flash.py"),
               "--fw", a.fw, "--host-ip", ip, "--https-port", str(a.https_port),
               "--broker-host", "127.0.0.1", "--broker-port", str(a.broker_port),
               "--ca", ca, "--cert", cert, "--key", key]
        if a.serial:
            ota += ["--serial", a.serial]
        rc = subprocess.call(ota)
    finally:
        bp.terminate()

    if rc == 0:
        print("\n==================================================================")
        print(" SUCCESS - the robot installed ESPHome and is rebooting.")
        print(" It will appear on your network as  litter-robot4-xxxxxx.local")
        print(" Add it in Home Assistant: Settings > Devices & Services > ESPHome,")
        print(" using that hostname (or its IP) and port 6053.")
        print("==================================================================")
    else:
        print("\nThe robot did not confirm success. Nothing on the mainboard was changed.")
        print("See docs/REVERT.md and docs/HOW-IT-WORKS.md.")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
