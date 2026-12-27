# Desk Buddy

A desk control panel for the whole house: a 7" touchscreen and two rotary dials, all ESP32, running ESPHome with
Home Assistant behind them.

**Status: design stage.** Nothing here has been built or tested on hardware yet.

## What is here

- `prototype/index.html`: a clickable version of the panel. Download it and open it in a browser. It uses made-up data and
  never contacts a home; its only outside request is for a web font. Garage doors, the lock and "everything off" need a
  one-second hold.
- [Shopping list](hardware/shopping-list.md)
- [Regression suite](regression/README.md) and [changelog](CHANGELOG.md)

## License

[MIT](LICENSE)
