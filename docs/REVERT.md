# Reverting

## Short version

Going back to stock Whisker firmware **over WiFi is not supported.** Treat the
conversion as one-way unless you are equipped to reflash the chip by wire.

## Why

Right after conversion, the robot's previous (stock) firmware still exists in the
ESP32's spare slot, but:

- there is no remote command in this tool to roll back to it, and
- any later ESPHome update will overwrite that spare slot, erasing the last copy
  of the stock firmware.

Restoring the stock experience would also require re-pointing the robot back at
Whisker's servers, which this tool does not keep information for.

## Removing it from Home Assistant

This does not change the robot, only Home Assistant:

Settings → Devices & Services → ESPHome → the Litter-Robot entry → **Delete**.

## If a conversion attempt did not finish

If `./dewhisker` did not reach the SUCCESS message, the robot's firmware was not
replaced and nothing on the mainboard changed. Power-cycle the robot and run the
tool again.
