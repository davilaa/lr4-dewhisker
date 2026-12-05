#!/usr/bin/env python3
"""
dewhisker OTA delivery.

Drives the Litter-Robot 4 *stock* firmware's own update mechanism to install a
custom image over WiFi, with no wires and no cloud:

    stock update path  =  AWS IoT Jobs (trigger over MQTT)  ->  esp_https_ota

Once the robot has been re-provisioned over BLE (see whiskerless) it trusts our
CA and connects to our MQTT broker instead of Whisker's AWS endpoint. This
process has two halves running together:

  1. An HTTPS server that serves the firmware image, presenting a certificate
     signed by our CA.
  2. An MQTT client on our broker that answers the robot's AWS-IoT-Jobs queries
     with a job whose jobDocument is:

         {"firmware": "<https url>", "type": "full", "version": "<ver>"}

The stock handler hands jobDocument["firmware"] straight to esp_https_ota, which
downloads over HTTPS and writes the ESP's *own* OTA partition. That is the ESP
self-flash path. It does not touch the mainboard PIC, globe-motor or laser
boards -- those are driven by a completely separate command parser that relays
over UART, and none of its fields appear in the job document above.

The key fact this relies on (that the ESP image URL goes under the key
"firmware") was recovered by disassembling the stock ESP image. See
docs/HOW-IT-WORKS.md.
"""
import argparse
import hashlib
import http.server
import json
import os
import socketserver
import ssl
import sys
import threading
import time

import paho.mqtt.client as mqtt


def log(m):
    print(f"{time.strftime('%H:%M:%S')} {m}", flush=True)


# ----------------------------- HTTPS firmware server -----------------------------
class FwHandler(http.server.BaseHTTPRequestHandler):
    fw = b""

    def log_message(self, *a):  # silence default logging
        pass

    def _send(self, body):
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_HEAD(self):
        log(f"HTTPS HEAD {self.path} <- {self.client_address[0]}")
        self._send(b"")

    def do_GET(self):
        log(f">>> HTTPS GET {self.path} <- {self.client_address[0]} (robot is downloading the image)")
        self._send(self.fw)
        log(f"    served {len(self.fw)} bytes")


def start_https(fw, port, cert, key):
    FwHandler.fw = fw
    httpd = socketserver.ThreadingTCPServer(("0.0.0.0", port), FwHandler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert, key)
    httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    log(f"HTTPS firmware server up on :{port}")
    return httpd


# ----------------------------- MQTT AWS-IoT-Jobs responder -----------------------------
class Jobs:
    def __init__(self, fw, url, version, thing=None):
        self.fw = fw
        self.url = url
        self.version = version
        self.thing = thing
        self.job_id = f"dewhisker-{int(time.time())}"
        self.queued_at = int(time.time())
        self.done = False
        self.failed = None
        log(f"image {len(fw)} bytes  md5={hashlib.md5(fw).hexdigest()}")
        log(f"firmware url: {url}")

    def job_doc(self):
        # The ESP image URL MUST go under "firmware" -- that key is what the stock
        # OTA handler feeds to esp_https_ota (the ESP self-flash). "type":"full" is
        # a complete image (not a delta patch); "version" just needs to differ from
        # the installed one. No peripheral/UART-relay fields are present, so only
        # the ESP application partition is written.
        return {"firmware": self.url, "type": "full", "version": self.version}

    def execution(self, status="QUEUED", ct=None):
        now = int(time.time())
        ex = {
            "jobId": self.job_id,
            "status": status,
            "queuedAt": self.queued_at,
            "lastUpdatedAt": now,
            "versionNumber": 1,
            "executionNumber": 1,
            "jobDocument": self.job_doc(),
        }
        if status == "IN_PROGRESS":
            ex["startedAt"] = now
        msg = {"timestamp": now, "execution": ex}
        if ct:
            msg["clientToken"] = ct
        return msg

    def offer(self, c, thing):
        doc = json.dumps(self.execution())
        c.publish(f"$aws/things/{thing}/jobs/notify-next", doc, qos=1)
        c.publish(f"$aws/things/{thing}/jobs/$next/get/accepted", doc, qos=1)
        log(f"offered job {self.job_id} -> {thing}")

    # paho v1/v2 callback signatures
    def on_connect(self, c, u, flags, rc, props=None):
        log(f"MQTT connected rc={rc}")
        c.subscribe("#", qos=1)
        c.subscribe("$aws/#", qos=1)
        if self.thing:
            self.offer(c, self.thing)

    def on_message(self, c, u, msg):
        t, p = msg.topic, msg.payload
        parts = t.split("/")
        thing = self.thing
        if len(parts) >= 3 and parts[0] == "$aws" and parts[1] == "things" and not thing:
            thing = self.thing = parts[2]
            log(f"learned robot id: {thing}")
        if len(parts) >= 3 and parts[0] == "prod" and parts[1] == "LR4" and not thing:
            thing = self.thing = parts[2]
            log(f"learned robot id: {thing}")

        echo = t.endswith("/accepted") or t.endswith("/rejected") or t.endswith("/notify-next")
        ct = None
        try:
            ct = json.loads(p).get("clientToken")
        except Exception:
            pass

        if "/jobs/" in t and "/update" in t and not echo:
            try:
                disp = json.dumps(json.loads(p))
            except Exception:
                disp = p[:400].decode("latin1", "replace")
            log(f">>> ROBOT JOB VERDICT: {disp[:500]}")
            jid = t.split("/jobs/")[1].split("/")[0]
            resp = {"timestamp": int(time.time())}
            if ct:
                resp["clientToken"] = ct
            if thing:
                c.publish(f"$aws/things/{thing}/jobs/{jid}/update/accepted", json.dumps(resp), qos=1)
            try:
                status = json.loads(p).get("status")
                if status == "SUCCEEDED":
                    self.done = True
                elif status == "FAILED":
                    self.failed = disp[:300]
            except Exception:
                pass

        # robot asks for the next / a specific pending job -> (re)offer.
        # `not echo` is essential: we are subscribed to '#', so we also receive
        # our own notify-next / *-accepted publishes. Acting on those would make
        # us answer ourselves in a tight loop.
        if thing and not echo and (t.endswith("/jobs/$next/get") or t.endswith("/jobs/get")):
            self.offer(c, thing)
        if thing and not echo and "/jobs/" in t and t.endswith("/get") and "$next" not in t:
            self.offer(c, thing)

        # robot claims the next job -> reply IN_PROGRESS so esp_https_ota starts
        if thing and not echo and t.endswith("/jobs/start-next"):
            c.publish(
                f"$aws/things/{thing}/jobs/start-next/accepted",
                json.dumps(self.execution("IN_PROGRESS", ct)),
                qos=1,
            )
            log(">>> start-next/accepted (IN_PROGRESS; expect the HTTPS download next)")


def make_client(client_id):
    try:
        return mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, client_id=client_id)  # paho 2.x
    except (AttributeError, TypeError):
        return mqtt.Client(client_id=client_id)  # paho 1.x


def main():
    ap = argparse.ArgumentParser(description="Deliver custom firmware to a re-provisioned Litter-Robot 4.")
    ap.add_argument("--fw", required=True, help="firmware image to flash")
    ap.add_argument("--host-ip", required=True, help="IP the robot reaches this computer at")
    ap.add_argument("--https-port", type=int, default=443)
    ap.add_argument("--broker-host", default="127.0.0.1")
    ap.add_argument("--broker-port", type=int, default=8883)
    ap.add_argument("--ca", required=True)
    ap.add_argument("--cert", required=True)
    ap.add_argument("--key", required=True)
    ap.add_argument("--serial", default=None, help="robot serial / MQTT id (auto-learned if omitted)")
    ap.add_argument("--version", default="1.3.99")
    ap.add_argument("--wait", type=int, default=600)
    a = ap.parse_args()

    fw = open(a.fw, "rb").read()
    if a.https_port == 443:
        url = f"https://{a.host_ip}/fw.bin"
    else:
        url = f"https://{a.host_ip}:{a.https_port}/fw.bin"

    start_https(fw, a.https_port, a.cert, a.key)

    jobs = Jobs(fw, url, a.version, a.serial)
    c = make_client("dewhisker-ota")
    c.on_connect = jobs.on_connect
    c.on_message = jobs.on_message
    c.tls_set(ca_certs=a.ca, cert_reqs=ssl.CERT_REQUIRED)
    c.tls_insecure_set(True)  # broker cert SAN is an IP; skip hostname matching
    c.connect(a.broker_host, a.broker_port, 60)
    c.loop_start()

    log(f"waiting up to {a.wait}s for the robot to connect, download and reboot ...")
    t0 = time.time()
    while time.time() - t0 < a.wait and not jobs.done and not jobs.failed:
        time.sleep(1)
    c.loop_stop()

    if jobs.done:
        log("DONE: robot reported SUCCEEDED -- rebooting into the new firmware")
        return 0
    if jobs.failed:
        log(f"robot reported FAILED: {jobs.failed}")
        return 3
    log("timed out waiting for the robot")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())