#!/usr/bin/env python3
"""
Offline self-test: stand up the broker + OTA responder, then play the role of a
robot and prove the full handshake works (job offer -> start-next -> HTTPS
download over our CA -> SUCCEEDED). Exercises everything except real Bluetooth
and the robot's internal flash write. Needs no root (high ports).
"""
import json, os, ssl, subprocess, sys, tempfile, time, urllib.request
import paho.mqtt.client as mqtt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FW = os.path.join(ROOT, "firmware", "LR4_ESPHome_2026.11.0.ota")
IP, BPORT, HPORT, SERIAL = "127.0.0.1", 18883, 18443, "SELFTEST123"


def mkclient(cid):
    try:
        return mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, client_id=cid)
    except (AttributeError, TypeError):
        return mqtt.Client(client_id=cid)


def main():
    d = tempfile.mkdtemp(prefix="dewhisker-selftest-")
    subprocess.check_call(["bash", os.path.join(HERE, "certs.sh"), d, IP])
    ca = f"{d}/ca.crt"
    import broker
    bp = broker.start_mosquitto(d, BPORT)
    ota = subprocess.Popen([sys.executable, os.path.join(HERE, "ota_flash.py"),
        "--fw", FW, "--host-ip", IP, "--https-port", str(HPORT),
        "--broker-host", IP, "--broker-port", str(BPORT),
        "--ca", ca, "--cert", f"{d}/server.crt", "--key", f"{d}/server.key",
        "--serial", SERIAL, "--wait", "40"])
    time.sleep(2)

    expect_bytes = os.path.getsize(FW)
    state = {"downloaded": 0, "jobid": None, "url": None, "started": False}

    def on_connect(c, u, f, rc, props=None):
        c.subscribe(f"$aws/things/{SERIAL}/jobs/#", qos=1)
        c.publish(f"$aws/things/{SERIAL}/jobs/$next/get", "{}", qos=1)

    def on_message(c, u, msg):
        try:
            data = json.loads(msg.payload)
        except Exception:
            return
        ex = data.get("execution")
        if not ex:
            return
        doc = ex.get("jobDocument", {})
        if ex.get("status") in (None, "QUEUED") and not state["started"]:
            state["jobid"] = ex["jobId"]; state["url"] = doc.get("firmware")
            c.publish(f"$aws/things/{SERIAL}/jobs/start-next", "{}", qos=1)
        elif ex.get("status") == "IN_PROGRESS" and not state["started"]:
            state["started"] = True
            ctx = ssl.create_default_context(cafile=ca)
            ctx.check_hostname = False
            with urllib.request.urlopen(state["url"], context=ctx, timeout=15) as r:
                state["downloaded"] = len(r.read())
            c.publish(f"$aws/things/{SERIAL}/jobs/{state['jobid']}/update",
                      json.dumps({"status": "SUCCEEDED"}), qos=1)

    robot = mkclient("selftest-robot")
    robot.on_connect = on_connect
    robot.on_message = on_message
    robot.tls_set(ca_certs=ca, cert_reqs=ssl.CERT_REQUIRED)
    robot.tls_insecure_set(True)
    robot.connect(IP, BPORT, 60)
    robot.loop_start()

    rc = ota.wait(timeout=45)
    robot.loop_stop(); bp.terminate()

    ok = (rc == 0 and state["downloaded"] == expect_bytes)
    print(f"\nSELFTEST: responder_rc={rc} downloaded={state['downloaded']}/{expect_bytes} "
          f"url={state['url']}")
    print("SELFTEST: PASS" if ok else "SELFTEST: FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
