# Setting up the panel

Not yet tried on real parts. Do the steps in order and keep the case open until the last one.

## 1. Check the parts

1. Read the version printed on the back of the screen's board. `firmware/screen.yaml` is for **V2.0**. For V1.1 to V1.3
   set `older_chip: "true"`. V1.0 also needs its four Wi-Fi data pins reversed (see the note in the file).
2. Power each part from a computer and look for damage.

## 2. Home Assistant

1. Copy `custom_components/desk_buddy` into Home Assistant's `config/custom_components/`.
2. Copy `firmware/desk_buddy.example.yaml` to `config/desk_buddy.yaml` and list your own things in it. Put anything that
   must never be switched (a water shutoff, an oven, power for a camera) under `never`.
3. Add `desk_buddy: !include desk_buddy.yaml` to `configuration.yaml`, check the configuration, and restart.

If the file asks for something the panel must not do, Home Assistant's log says what, and the panel stays off.

## 3. The screen and the dials

1. In the ESPHome Device Builder, copy in the `firmware` folder's YAML files and `desk_ui.h`.
2. Add the names in `firmware/secrets.example.yaml` to ESPHome's own secrets, with your values.
3. Plug one part at a time into the computer and install `dial-bottom.yaml`, then `dial-top.yaml`, then `screen.yaml`.
   Later updates go over Wi-Fi.
4. Home Assistant finds each one. Add it, and leave **Allow the device to perform Home Assistant actions off**.

## 4. Test before closing the case

- Tap a card and turn the bottom dial. Hold a card to give it to the top dial. Hold the bottom dial to change page.
- **Garage doors:** stand where you can see the door the first time, and check that a tap does nothing.
- Read the USB power meter with all three on, bright and busy. Then choose the charger, splitter and cable.
- Leave everything running for a few days. If the screen restarts, see the Wi-Fi note in `screen.yaml`.
- Print `hardware/case/plate.3mf` first and try it on a dial before printing the rest.
- After closing the case, feel it for heat during the first few hours.

## If something is wrong

| What you see | Try |
|---|---|
| "Waiting" or "No Home Assistant" | Add the device in Home Assistant; check that its name is unchanged |
| The dial turns the wrong way | Swap `pin_a` and `pin_b` in `dial.yaml` |
| The dial moves two steps per click, or half | Change `resolution` in `dial.yaml` to 2, or the step in `desk_ui.h` |
| Wrong colors | Change `color_order` or `invert_colors` for that display |
| The screen stays black | Check the board version in step 1 |
