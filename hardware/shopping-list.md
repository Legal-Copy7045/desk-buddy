# Shopping list

Prices in US dollars before tax and shipping, checked December 27, 2026. Buy the first dial before the rest.

## Core parts

| Qty | Part | About | Notes |
|---|---|---|---|
| 1 | [Waveshare ESP32-P4-WIFI6-Touch-LCD-7B](https://www.waveshare.com/esp32-p4-wifi6-touch-lcd-7b.htm), 7", 1024x600 | $49 | The version **without** the camera. Not the similar 720x1280 "7-inch" board: the case and layout won't fit it |
| 2 | [Elecrow CrowPanel 1.28" rotary display](https://www.elecrow.com/crowpanel-1-28inch-hmi-esp32-rotary-display-240-240-ips-round-touch-knob-screen.html) (DHE38128D) | $26-29 each | Each comes with a 20 in (50 cm) MX1.25-to-USB cable |

## Power: one charger, one cable to the panel

| Qty | Part | About | Notes |
|---|---|---|---|
| 1 | USB charger, UL or ETL listed, 5 V at 3 A or more on one port | $10-15 | |
| 1 | USB power splitter, one plug to three USB-A sockets, rated for 3 A | $6-10 | Sits inside the case. Its plug must match the charger's port |
| 1 | USB extension cable, 6 ft, rated for 3 A | $7-10 | Charger to the splitter |
| 1 | USB-A to USB-C cable, 1 ft, that carries data | $5-7 | Splitter to the screen; also loads the screen's first software from a computer |

The dials use the cables that come with them. They are rated 5 V, 1 A each; the screen's draw isn't published on its
product page, so **measure the total with a USB power meter before closing the case**. Over 3 A, use a charger port and
splitter rated for more, or a second cable.

## Case

| Qty | Part | About | Notes |
|---|---|---|---|
| 1 | PETG or PLA filament, 1 kg | $15-25 | Skip it if you have some |
| | Screws and feet | $5-10 | **Wait**: sizes are confirmed when the case design is finished |

**Total:** about $149-184 with filament and power, or about $100-107 for the screen and two dials alone.

## Not needed

A Raspberry Pi, a microSD card, batteries, or a speaker. Home Assistant must already be running.
