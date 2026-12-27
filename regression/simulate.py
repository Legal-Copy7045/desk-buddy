#!/usr/bin/env python3
"""Runs the screen and a dial on this computer against a made-up house: real taps and turns, the real rules.

Usage: simulate.py [screenshot folder]
Build first: esphome compile firmware/sim/screen-sim.yaml firmware/sim/dial-sim.yaml (needs libsdl2-dev).
Needs aioesphomeapi (it comes with ESPHome), Xvfb, xdotool and ImageMagick. This stands in for Home Assistant; the
integration itself is tested in tests/test_home_assistant.py.
"""

import asyncio
import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from aioesphomeapi import APIClient

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "firmware/sim/.esphome/build"
spec = importlib.util.spec_from_file_location("panel", ROOT / "custom_components/desk_buddy/panel.py")
P = importlib.util.module_from_spec(spec)
sys.modules["panel"] = P
spec.loader.exec_module(P)
S = P.State

LAMP = {"supported_color_modes": ["brightness"]}
STATES = {
    "light.lamp": S("on", LAMP | {"brightness": 128}), "light.shelf": S("off", LAMP), "switch.fan": S("off"),
    "media_player.desk": S("playing", {"volume_level": 0.3, "media_title": "A made-up song"}),
    "climate.hall": S("heat", {"temperature": 68, "current_temperature": 66, "min_temp": 45, "max_temp": 90}),
    "cover.garage": S("closed", {"device_class": "garage"}), "lock.front": S("locked"),
    "sensor.outside": S("41", {"unit_of_measurement": "°F"}), "scene.movie": S("unknown"),
    "number.pit": S("225", {"min": 150, "max": 500, "step": 5, "unit_of_measurement": "°F"}),
    "sensor.pit": S("223", {"unit_of_measurement": "°F"}), "sensor.brisket": S("164", {"unit_of_measurement": "°F"}),
}
PAGES = [
    {"name": "Home", "cards": [
        {"entity": "light.lamp", "name": "Desk lamp"}, {"entity": "light.shelf", "name": "Shelf lights"},
        {"entity": "switch.fan", "name": "Fan"}, {"entity": "media_player.desk", "name": "Office speaker"},
        {"entity": "climate.hall", "name": "Heating"}, {"entity": "cover.garage", "name": "Garage door"},
        {"entity": "lock.front", "name": "Front door"}, {"entity": "sensor.outside", "name": "Outside"},
        {"entity": "scene.movie", "name": "Movie night"}, {"all_off": True}]},
    {"name": "Smoker", "cards": [{"entity": "sensor.pit", "name": "Pit now"}, {"entity": "number.pit", "name": "Pit target"},
                                 {"entity": "sensor.brisket", "name": "Brisket"}]},
]
RAIL, HEAD, GAP = 150, 64, 12
CARD_W, CARD_H = (1024 - RAIL - GAP * 5) // 4, (600 - HEAD - GAP * 3) // 3


class House:
    """Applies the actions the panel asks for."""

    def __init__(self) -> None:
        self.states = dict(STATES)
        self.calls: list[str] = []

    def run(self, call: P.Call) -> None:
        entity = call.data["entity_id"]
        self.calls.append(f"{call.service} {entity}")
        old = self.states[entity]
        attributes = dict(old.attributes)
        state = {"turn_on": "on", "turn_off": "off", "open_cover": "open", "close_cover": "closed", "unlock": "unlocked",
                 "lock": "locked", "media_pause": "paused", "media_play": "playing"}.get(call.service, old.state)
        if entity.startswith("scene."):
            state = old.state
        if "brightness_pct" in call.data:
            attributes["brightness"] = round(call.data["brightness_pct"] * 2.55)
        elif call.service == "turn_on" and entity.startswith("light."):
            attributes.setdefault("brightness", 255)
        attributes |= {k: call.data[k] for k in ("temperature", "volume_level") if k in call.data}
        if "value" in call.data:
            state = str(call.data["value"])
        self.states[entity] = S(state, attributes)


class Device:
    def __init__(self, role: str, program: str, port: int, display: int, size: str) -> None:
        self.role, self.program, self.port, self.display, self.size = role, program, port, display, size
        self.sent = ""

    async def start(self, on_event) -> None:
        quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        self.env = os.environ | {"DISPLAY": f":{self.display}"}
        self.x = subprocess.Popen(["Xvfb", f":{self.display}", "-screen", "0", f"{self.size}x24", "-nolisten", "tcp"], **quiet)
        await asyncio.sleep(1)
        path = BUILD / self.program / ".pioenvs" / self.program / "program"
        self.log = open(f"/tmp/desk-{self.role}.log", "w")
        self.p = subprocess.Popen([str(path)], env=self.env, stdout=self.log, stderr=self.log)
        await asyncio.sleep(2)
        self.api = APIClient("127.0.0.1", self.port, None)
        await self.api.connect(login=True)
        _, actions = await self.api.list_entities_services()
        self.actions = {a.name: a for a in actions}
        self.api.subscribe_service_calls(lambda call: on_event(self.role, call))

    async def do(self, action: str, **data) -> None:
        result = self.api.execute_service(self.actions[action], data)
        if asyncio.iscoroutine(result):
            await result

    def mouse(self, *what) -> None:
        subprocess.run(["xdotool", *map(str, what)], env=self.env, check=True)

    def picture(self, path: Path) -> None:
        subprocess.run(["import", "-window", "root", str(path)], env=self.env, check=True)

    def stop(self) -> None:
        for name in ("p", "x"):
            if hasattr(self, name):
                getattr(self, name).kill()


class Bench:
    def __init__(self) -> None:
        self.house = House()
        self.panel = P.Panel(P.build_pages(PAGES, set()))
        self.screen = Device("screen", "desk-screen", 16053, 81, "1024x600")
        self.dial = Device("bottom", "desk-dial-bottom", 16054, 82, "360x360")
        self.events: list[str] = []
        self.failed = 0

    def event(self, role: str, call) -> None:
        if not call.is_event or call.service != "esphome.desk_buddy":
            self.events.append("NOT ALLOWED " + call.service)
            return
        d = call.data
        self.events.append(f"{role} {d['op']}")
        for c in self.panel.handle(role, d["op"], d["id"], d["value"], self.house.states, time.monotonic()):
            self.house.run(c)
        asyncio.get_running_loop().create_task(self.push())

    async def push(self) -> None:
        if not hasattr(self.dial, "actions"):
            return
        now = time.monotonic()
        for device, shown in ((self.screen, self.panel.screen(self.house.states, now)),
                              (self.dial, self.panel.dial("bottom", self.house.states, now))):
            payload = json.dumps(shown, ensure_ascii=False)
            if payload != device.sent:
                device.sent = payload
                await device.do("render", payload=payload)

    def spot(self, n: int, toggle: bool = False) -> tuple[int, int]:
        x = RAIL + GAP + (n % 4) * (CARD_W + GAP) + (CARD_W - 50 if toggle else 40)
        return x, HEAD + (n // 4) * (CARD_H + GAP) + (CARD_H - 48 if toggle else 40)

    async def tap(self, n: int, toggle: bool = False, hold: float = 0.1) -> None:
        self.screen.mouse("mousemove", *self.spot(n, toggle), "mousedown", 1)
        await asyncio.sleep(hold)
        self.screen.mouse("mouseup", 1)
        await asyncio.sleep(0.5)

    def check(self, what: str, ok: bool) -> None:
        self.failed += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {what}" + ("" if ok else f"  calls={self.house.calls} events={self.events[-6:]}"))

    async def expect(self, what: str, *calls: str) -> None:
        self.check(what, self.house.calls == list(calls))
        self.house.calls.clear()

    async def run(self, out: Path) -> None:
        await self.screen.start(self.event)
        await self.dial.start(self.event)
        await self.push()
        await asyncio.sleep(3.5)
        self.check("both say hello when Home Assistant connects",
                   {"screen hello", "bottom hello"} <= set(self.events))
        self.screen.picture(out / "home.png")
        await self.tap(1, toggle=True)
        await self.expect("the switch on a card turns it on", "turn_on light.shelf")
        await self.tap(0)
        await self.expect("tapping a card only chooses it", )
        self.check("the bottom dial has the lamp", self.panel.focus["bottom"] == P.card_id("light.lamp"))
        await self.dial.do("sim_turn", clicks=5)
        await asyncio.sleep(1)
        self.check("turning the dial dims the lamp", self.house.states["light.lamp"].attributes["brightness"] == 191)
        self.house.calls.clear()
        self.dial.picture(out / "dial-lamp.png")
        await self.dial.do("sim_press")
        await asyncio.sleep(0.5)
        await self.expect("pressing the dial turns the lamp off", "turn_off light.lamp")
        await self.tap(5)
        await self.tap(5, hold=0.9)
        await self.dial.do("sim_press")
        await asyncio.sleep(0.5)
        await self.expect("a tap, a short hold or a dial press doesn't open the garage")
        self.screen.mouse("mousemove", *self.spot(5), "mousedown", 1)
        await asyncio.sleep(0.9)
        self.screen.picture(out / "garage-hold.png")
        await asyncio.sleep(1.1)
        self.screen.mouse("mouseup", 1)
        await asyncio.sleep(0.5)
        await self.expect("a full hold opens it, once", "open_cover cover.garage")
        await self.tap(4, hold=1)
        self.check("holding a card gives it to the top dial", self.panel.focus["top"] == P.card_id("climate.hall"))
        await self.tap(9)
        await self.expect("everything off needs a hold")
        await self.tap(9, hold=1.8)
        await self.expect("everything off, but never the doors", "turn_off light.shelf", "media_pause media_player.desk")
        await self.tap(9)
        await self.expect("undo puts them back", "turn_on light.shelf", "media_play media_player.desk")
        self.screen.mouse("mousemove", 70, 112, "mousedown", 1)
        await asyncio.sleep(0.1)
        self.screen.mouse("mouseup", 1)
        await asyncio.sleep(0.6)
        self.check("the Smoker page opens", self.panel.page == 1)
        await self.tap(1)
        await self.dial.do("sim_turn", clicks=5)
        await asyncio.sleep(1)
        await self.expect("a new pit target waits for a press")
        self.dial.picture(out / "dial-smoker.png")
        self.screen.picture(out / "smoker.png")
        await self.dial.do("sim_press")
        await asyncio.sleep(0.5)
        self.check("the press sets it to 250", float(self.house.states["number.pit"].state) == 250)
        await self.dial.do("sim_hold")
        await asyncio.sleep(0.4)
        self.dial.picture(out / "dial-pages.png")
        await self.dial.do("sim_turn", clicks=-1)
        await asyncio.sleep(0.8)
        self.check("the dial changes the page", self.panel.page == 0)
        self.check("the devices only sent panel events", not [e for e in self.events if e.startswith("NOT")])
        self.check("both programs are still running", self.screen.p.poll() is None and self.dial.p.poll() is None)


async def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "regression/out/simulate")
    out.mkdir(parents=True, exist_ok=True)
    bench = Bench()
    try:
        await bench.run(out)
    finally:
        bench.screen.stop()
        bench.dial.stop()
    return 1 if bench.failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
