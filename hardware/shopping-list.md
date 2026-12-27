# Shopping list

Prices in US dollars before tax and shipping, checked December 27, 2026. Buy the first dial before the rest.

## Core parts

| Qty | Part | About | Notes |
|---|---|---|---|
| 1 | [Elecrow CrowPanel Advanced 7" ESP32-P4](https://www.elecrow.com/crowpanel-advanced-7inch-esp32-p4-hmi-ai-display-1024x600-ips-touch-screen-with-wifi-6-compatible-with-arduino-lvgl-micropython.html), 1024x600 | $49 | Ask for the latest version (V2.0). No add-on module needed. Not the cheaper 800x480 7" panels |
| 2 | [Elecrow CrowPanel 1.46" rotary display](https://www.elecrow.com/crowpanel-1-46inch-hmi-esp32-rotary-display-360-360-ips-round-touch-knob-screen.html) (DHR55146D), 360x360 | $27-30 each | Each comes with a 20 in (50 cm) MX1.25-to-USB cable |

## Power: one charger, one cable to the panel

| Qty | Part | About | Notes |
|---|---|---|---|
| 1 | USB charger, UL or ETL listed, 5 V, enough for the measured total (4 A worst case) | $10-20 | **Wait**: choose it after measuring |
| 1 | USB power splitter, one plug to three USB-A sockets, rated for the measured total | $6-10 | **Wait.** Sits inside the case: up to about 75 x 22 x 16 mm (3 x 7/8 x 5/8 in). Its plug must match the charger's port |
| 1 | USB extension cable, 6 ft, rated for the measured total | $7-10 | **Wait.** Charger to the splitter |
| 1 | USB-A to USB-C cable, 1 ft, with a **right-angle USB-C end**, that carries data | $5-10 | Splitter to the screen. **Wait** until the case is refitted to this screen |
| 1 | USB power meter, 5 V, 3 A | $4-7 | To choose the splitter |

The dials use the cables that come with them. The maker rates the screen at 5 V, 2 A and each dial at 5 V, 1 A: 4 A in
the worst case. **Measure the real total with the USB power meter** before choosing the charger, splitter and cable.

## Case

**Wait: the case is being refitted to these parts**, so don't print it or buy its screws yet. It will need PETG
(about 3/4 lb or a little more), a few grams of two more colors for the dial rings, and four stick-on rubber feet.

## Not needed

A Raspberry Pi, a microSD card, batteries, or a speaker. Home Assistant must already be running.
