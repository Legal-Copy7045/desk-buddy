# Desk Buddy

A whole-house desk panel: a 7" ESP32-P4 touchscreen and two ESP32-S3 rotary dials on ESPHome, with Home Assistant
doing the work. Design stage: nothing has run on hardware yet, so never write that something works on a device
until it has been tried on one.

- `prototype/index.html`: the clickable design, one file, made-up data. `hardware/`: the shopping list.
- `custom_components/desk_buddy/panel.py`: every rule about what a touch or turn may do; the devices decide nothing.
  `firmware/desk_ui.h`: what they draw. `firmware/sim/` + `regression/simulate.py`: both running on a computer.
- Check: `python3 regression/run.py check`; everything: `python3 regression/run.py` (needs Playwright).

## Rules
- **Public repository.** No real names, places, room lists, camera names, device or entity IDs, hostnames, MAC
  addresses, Wi-Fi names or credentials: made-up ones only. Commit with the no-reply address.
- Garage doors, locks and "everything off" always need a deliberate hold. Ovens and water shutoffs are never switched.
- Smoker changes are proposed on the dial and sent only on a press.
- The panel may only ask Home Assistant for a fixed list of actions; don't turn on "Allow the device to perform Home
  Assistant actions".
- Follow the project standard (`.github/standard.yaml`): every merge to `main` bumps `VERSION` and `CHANGELOG.md`.
