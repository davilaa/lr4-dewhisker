#!/usr/bin/env bash
# Install everything the tool needs: system packages + a local Python venv.
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
echo "[*] dewhisker setup"

if [[ "$(uname)" == "Linux" ]] && command -v apt-get >/dev/null 2>&1; then
  sudo apt-get update -qq
  sudo apt-get install -y python3 python3-venv python3-pip mosquitto openssl bluez
elif [[ "$(uname)" == "Darwin" ]]; then
  command -v brew >/dev/null 2>&1 || { echo "install Homebrew first: https://brew.sh"; exit 1; }
  brew install python mosquitto openssl || true
else
  echo "[!] Unknown platform - install manually: python3, mosquitto, openssl, bluez"
fi

python3 -m venv "$DIR/.venv"
"$DIR/.venv/bin/pip" install --quiet --upgrade pip
"$DIR/.venv/bin/pip" install --quiet -r "$DIR/requirements.txt"
echo "[*] done."
echo "[*] Put the robot in Bluetooth setup/pairing mode, then run:  sudo ./dewhisker"
