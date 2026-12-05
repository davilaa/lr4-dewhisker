"""Start a local mosquitto broker (TLS) as a subprocess for the conversion run."""
import getpass
import os
import socket
import subprocess
import time

# `user` pins mosquitto to the account that owns the (root-readable) key, so it
# does not drop to the system `mosquitto` user and lose access to it.
CONF = """\
listener {port}
cafile {d}/ca.crt
certfile {d}/server.crt
keyfile {d}/server.key
require_certificate false
allow_anonymous true
user {user}
log_dest stdout
"""


def start_mosquitto(certdir, port=8883):
    path = os.path.join(certdir, "mosquitto.conf")
    with open(path, "w") as f:
        f.write(CONF.format(port=port, d=certdir, user=getpass.getuser()))
    p = subprocess.Popen(["mosquitto", "-c", path],
                         stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    for _ in range(50):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return p
        except OSError:
            time.sleep(0.1)
    p.terminate()
    raise RuntimeError(f"mosquitto did not open port {port}")
