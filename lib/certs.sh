#!/usr/bin/env bash
# Generate a throwaway CA + server certificate for the local broker and the
# local HTTPS firmware server. The server cert's SAN is the IP the robot will
# connect to. These are regenerated on each run; only the CA public cert is
# pushed into the robot (over BLE, by whiskerless) so it will trust our servers.
set -euo pipefail
OUT="${1:?usage: certs.sh <outdir> <host-ip>}"
IP="${2:?usage: certs.sh <outdir> <host-ip>}"
mkdir -p "$OUT"
if [[ -f "$OUT/ca.crt" && -f "$OUT/server.crt" ]]; then
  echo "certs already present in $OUT"; exit 0
fi
openssl genrsa -out "$OUT/ca.key" 2048 2>/dev/null
openssl req -x509 -new -nodes -key "$OUT/ca.key" -sha256 -days 3650 \
  -subj "/CN=dewhisker-local-ca" \
  -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" \
  -out "$OUT/ca.crt" 2>/dev/null
openssl genrsa -out "$OUT/server.key" 2048 2>/dev/null
openssl req -new -key "$OUT/server.key" -subj "/CN=$IP" -out "$OUT/server.csr" 2>/dev/null
cat > "$OUT/server.ext" <<EXT
basicConstraints = CA:FALSE
keyUsage = digitalSignature,keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = IP:$IP
EXT
openssl x509 -req -in "$OUT/server.csr" -CA "$OUT/ca.crt" -CAkey "$OUT/ca.key" \
  -CAcreateserial -out "$OUT/server.crt" -days 3650 -sha256 -extfile "$OUT/server.ext" 2>/dev/null
chmod 600 "$OUT"/*.key
echo "wrote CA + server cert (SAN IP:$IP) to $OUT"
