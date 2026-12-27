"""Desk Buddy: a touchscreen and two dials for the whole house.

The three devices send `esphome.desk_buddy` events. This works out which device an event came from, lets panel.py
decide what it means, runs the action, and sends each device what to show.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any

import homeassistant.helpers.config_validation as cv
import voluptuous as vol
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.event import async_call_later, async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.typing import ConfigType
from datetime import timedelta

from .panel import Call, ConfigProblem, Panel, State, build_pages

_LOGGER = logging.getLogger(__name__)

DOMAIN = "desk_buddy"
EVENT = "esphome.desk_buddy"

CARD = vol.All(
    vol.Schema({
        vol.Exclusive("entity", "what"): cv.entity_id,
        vol.Exclusive("all_off", "what"): vol.Equal(True),
        vol.Optional("name"): cv.string,
        vol.Optional("hold"): cv.boolean,
        vol.Optional("read_only"): cv.boolean,
        vol.Optional("keep_on"): cv.boolean,
        vol.Optional("confirm"): cv.boolean,
    }),
    cv.has_at_least_one_key("entity", "all_off"),
)

CONFIG_SCHEMA = vol.Schema({
    DOMAIN: vol.Schema({
        vol.Optional("screen", default="desk-screen"): cv.string,
        vol.Optional("top_dial", default="desk-dial-top"): cv.string,
        vol.Optional("bottom_dial", default="desk-dial-bottom"): cv.string,
        vol.Optional("top_start"): cv.entity_id,
        vol.Optional("bottom_start"): cv.entity_id,
        vol.Optional("never", default=[]): vol.All(cv.ensure_list, [cv.entity_id]),
        vol.Required("pages"): vol.All(cv.ensure_list, vol.Length(min=1, max=20), [vol.Schema({
            vol.Required("name"): cv.string,
            vol.Required("cards"): vol.All(cv.ensure_list, vol.Length(min=1, max=24), [CARD]),
        })]),
    }),
}, extra=vol.ALLOW_EXTRA)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    if DOMAIN not in config:
        return True
    settings = config[DOMAIN]
    never = set(settings["never"])
    try:
        panel = Panel(build_pages(settings["pages"], never), never, settings.get("top_start"),
                      settings.get("bottom_start"))
    except ConfigProblem as problem:
        _LOGGER.error("Desk Buddy is off: %s", problem)
        return False
    link = Link(hass, panel, {"screen": settings["screen"], "top": settings["top_dial"],
                              "bottom": settings["bottom_dial"]})
    link.start()
    hass.data[DOMAIN] = link
    return True


class Link:
    """Carries events in and drawings out."""

    def __init__(self, hass: HomeAssistant, panel: Panel, names: dict[str, str]) -> None:
        self.hass = hass
        self.panel = panel
        self.names = names
        self._sent: dict[str, str] = {}
        self._waiting: asyncio.TimerHandle | None = None
        self._timeout: Any = None

    @callback
    def start(self) -> None:
        self.hass.bus.async_listen(EVENT, self._event)
        self.hass.bus.async_listen(EVENT_HOMEASSISTANT_STARTED, lambda _: self.hass.add_job(self._refresh))
        async_track_state_change_event(self.hass, self.panel.entities(), self._changed)
        async_track_time_interval(self.hass, self._refresh, timedelta(minutes=1))

    def _states(self) -> dict[str, State]:
        found = {}
        for entity in self.panel.entities():
            if (state := self.hass.states.get(entity)) is not None:
                found[entity] = State(state.state, dict(state.attributes))
        return found

    def _role(self, device_id: str | None) -> str | None:
        """Which of the three devices this is, from Home Assistant's own records, never from what it says."""
        device = dr.async_get(self.hass).async_get(device_id) if device_id else None
        if device is None:
            return None
        for entry_id in device.config_entries:
            entry = self.hass.config_entries.async_get_entry(entry_id)
            if entry is not None and entry.domain == "esphome":
                for role, name in self.names.items():
                    if entry.data.get("device_name") == name:
                        return role
        return None

    async def _event(self, event: Event) -> None:
        role = self._role(event.data.get("device_id"))
        if role is None:
            _LOGGER.warning("Ignored a Desk Buddy event from a device that isn't part of the panel")
            return
        op = str(event.data.get("op", ""))
        if op == "hello":
            self._sent.pop(role, None)
            self._soon()
            return
        calls = self.panel.handle(role, op, str(event.data.get("id", "")), event.data.get("value"), self._states(),
                                  time.monotonic())
        self._soon()
        await asyncio.gather(*(self._run(call) for call in calls))

    async def _run(self, call: Call) -> None:
        try:
            await self.hass.services.async_call(call.domain, call.service, call.data, blocking=True)
        except (HomeAssistantError, vol.Invalid) as problem:
            _LOGGER.warning("%s.%s didn't work: %s", call.domain, call.service, problem)

    @callback
    def _changed(self, _: Event) -> None:
        self._soon()

    @callback
    def _refresh(self, *_: Any) -> None:
        """Once a minute everything is sent again, in case a device missed something."""
        self._sent.clear()
        self._soon()

    @callback
    def _soon(self) -> None:
        if self._waiting is None:
            self._waiting = self.hass.loop.call_later(0.05, self._push)

    @callback
    def _push(self, *_: Any) -> None:
        self._waiting = None
        now, states = time.monotonic(), self._states()
        for role, name in self.names.items():
            service = f"{name.replace('-', '_')}_render"
            if not self.hass.services.has_service("esphome", service):
                self._sent.pop(role, None)
                continue
            shown = self.panel.screen(states, now) if role == "screen" else self.panel.dial(role, states, now)
            payload = json.dumps(shown, separators=(",", ":"), ensure_ascii=False)
            if self._sent.get(role) == payload:
                continue
            self._sent[role] = payload
            self.hass.async_create_task(self._send(role, service, payload))
        if self._timeout is not None:
            self._timeout()
            self._timeout = None
        if (left := self.panel.next_change(now)) is not None:
            self._timeout = async_call_later(self.hass, left + 0.1, self._expired)

    @callback
    def _expired(self, *_: Any) -> None:
        self._timeout = None
        self._soon()

    async def _send(self, role: str, service: str, payload: str) -> None:
        try:
            await self.hass.services.async_call("esphome", service, {"payload": payload}, blocking=True)
        except (HomeAssistantError, vol.Invalid) as problem:
            self._sent.pop(role, None)
            _LOGGER.debug("%s didn't take the update: %s", role, problem)
