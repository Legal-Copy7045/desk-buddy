# Desk Buddy

A desk control panel for the whole house: a 7" touchscreen and two rotary dials, all ESP32, running ESPHome with
Home Assistant behind them.

**Status: ready to try, not yet tried.** The software compiles for the real parts and passes its tests in a
simulator. Nothing here has run on hardware yet.

## What is here

- `prototype/index.html`: a clickable version of the panel. Download it and open it in a browser. It uses made-up data and
  never contacts a home; its only outside request is for a web font. Garage doors, the lock and "everything off" need a
  one-second hold.
- `firmware/`: the software for the screen and the dials (ESPHome). `custom_components/desk_buddy/`: the Home Assistant
  integration that decides what they show and may do. [Set it up](docs/setup.md)
- [The case](hardware/case/README.md): print files
- [Shopping list](hardware/shopping-list.md)
- [Regression suite](regression/README.md) and [changelog](CHANGELOG.md)

## What the panel may do

The screen and dials send only a card's id and what was done to it. The integration accepts that only from the three
devices named in its configuration, and acts only on the things listed there. Doors and locks always need a 1.5 second
hold on the screen. Things under `never` can be shown but not switched, and valves, water heaters, sirens and alarm
panels can't be added as cards. An oven or water shutoff that appears as an ordinary switch must be listed under `never`.

## License

[MIT](LICENSE)
