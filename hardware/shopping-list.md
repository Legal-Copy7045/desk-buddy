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
| 1 | USB power splitter, one plug to three USB-A sockets, rated for 3 A | $6-10 | Sits inside the case: up to about 75 x 22 x 16 mm (3 x 7/8 x 5/8 in). Its plug must match the charger's port |
| 1 | USB extension cable, 6 ft, rated for 3 A | $7-10 | Charger to the splitter |
| 1 | USB-A to USB-C cable, 1 ft, with a **right-angle USB-C end**, that carries data | $5-10 | Splitter to the screen. There is only about 1/2 in beside the screen's ports |
| 1 | USB power meter, 5 V, 3 A | $4-7 | To choose the splitter |

The dials use the cables that come with them. They are rated 5 V, 1 A each; the screen's draw isn't published on its
product page, so **measure the total with a USB power meter before closing the case**. Over 3 A, use a charger port and
splitter rated for more, or a second cable.

## Case

Printed in PETG or PLA: about 340 g (3/4 lb), plus a few grams of a second and third color for the dial rings. No
heat-set inserts.

| Qty | Part | Use |
|---|---|---|
| 4 | M3 x 20 mm button head screw | Screen bars to the front |
| 6 | M3 x 8 mm button head screw | Dial plates |
| 3 | M3 x 8 mm countersunk screw | Underneath |
| 3 | M3 nut | In the front's bottom blocks |
| 4 | M2 x 6 mm pan head screw | Dials to their plates |
| 4 | M2.5 x 8 mm pan head screw | Bars to the screen. **The thread is a guess**: start one by hand first |
| 4 | Stick-on rubber foot, 10 x 2.5 mm | Needed: without them a press can slide the panel |
| | Double-sided foam tape, 3 small zip ties | Splitter and cable |

**Before printing, measure the screen**: glass to the tips of its corner posts (the case takes 13-18 mm), the posts'
thread, and where they sit relative to the glass. The maker publishes none of these.

## Not needed

A Raspberry Pi, a microSD card, batteries, or a speaker. Home Assistant must already be running.
