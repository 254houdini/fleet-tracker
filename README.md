# fleet-tracker

The device side of [fleet-stream](../fleet-stream): a GPS tracker designed in KiCad, an enclosure designed in
build123d, and a virtual tracker that runs the firmware logic on a PC and shows the device in 3D.
It is not connected to fleet-stream yet.

| Part | What it is |
|---|---|
| `hardware/` | 62 x 46 mm, 4-layer PCB: Quectel BG95-M3 (LTE-M / NB-IoT / EGPRS + GNSS), MFF2 eSIM, USB-C charging, 1-cell LiPo, u.FL antennas. Schematic and board are generated from `hardware/tools/design.py`. ERC 0, DRC 0 (with schematic parity). |
| `enclosure/` | Two-part case (74 x 58 x 22.6 mm) with standoffs, USB-C port, light pipes, power button, GNSS patch and LTE flex antenna under the lid. STEP + STL for printing. |
| `device/` | Virtual tracker: boot, eSIM profile download, LTE-M attach, GNSS fix, ping buffering in dead zones, batch uplink, battery and brown-out. Pings use fleet-stream's ping v1 format. |
| `viewer/` | Browser 3D view of board + case (explode, inside view, eSIM highlight), live device state, LEDs, controls and a route map. |

## Run it

```
py device\server.py          # then open http://127.0.0.1:8765
```

Press **Power key** and watch: boot, eSIM profile download, network attach, GNSS fix, then pings.
Try **Enter tunnel** (pings buffer on the device, nothing is lost), **Disable eSIM**, **Plug USB-C**,
**Drain battery** (brown-out). Uplinked batches are written to `device/outbox/uplink.ndjson`, one JSON array
per line, exactly what would be POSTed to fleet-stream's `POST /pings`.

Tests: `py -m unittest discover -s device` (includes a contract test against fleet-stream's golden ping file).

## Rebuild

```
# KiCad 10 bundled python
<kicad>\bin\python.exe hardware\tools\make_footprints.py
<kicad>\bin\python.exe hardware\tools\gen_schematic.py
<kicad>\bin\python.exe hardware\tools\gen_pcb.py
kicad-cli pcb drc --refill-zones --save-board --schematic-parity hardware\fleet-tracker.kicad_pcb
kicad-cli pcb export glb --user-origin 131x123mm --include-tracks --include-pads --include-silkscreen --include-soldermask --no-dnp -o viewer\models\board.glb hardware\fleet-tracker.kicad_pcb

# build123d (python -m venv .venv; .venv\Scripts\pip install build123d==0.13.0)
.venv\Scripts\python.exe hardware\tools\make_models.py    # STEP models KiCad doesn't ship
.venv\Scripts\python.exe enclosure\enclosure.py
```

## Limits: read before ordering anything

- **Not reviewed for manufacture.** Check every footprint and pin against the datasheets, especially the
  MFF2 eSIM pad map (`hardware/tools/make_footprints.py`), which differs between eUICC vendors.
- **RF is not designed, only laid out.** The 0.3 mm antenna traces are a placeholder for 50 ohm. The real
  width comes from the fab's stackup, and the pi networks (C7-C10) need tuning with a VNA.
- **BG95 module inner pads use via-in-pad.** These vias must be filled and capped (an extra fab option).
- **The eSIM and network are simulated.** The EID and ICCID are fake. A real IoT eSIM profile download
  (GSMA SGP.32) needs an operator.
- **Power figures are rough averages**, not measurements. LED blink patterns are illustrative; check the BG95
  datasheet for the real NET_STATUS behaviour.
- **3D models** for the BG95, eSIM and JST connector are simple shapes from nominal package dimensions.
