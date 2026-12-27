"""The integration inside a real Home Assistant core: who may send events, what runs, and what the devices are sent."""

import asyncio
import json

import pytest
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.desk_buddy.panel import card_id


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    yield


CONFIG = {"desk_buddy": {"never": ["switch.oven"], "pages": [{"name": "Home", "cards": [
    {"entity": "light.lamp", "name": "Lamp"}, {"entity": "lock.front"}, {"all_off": True}]}]}}


async def settle(hass):
    await asyncio.sleep(0.1)  # the panel gathers changes for 50 ms
    await hass.async_block_till_done()


async def start(hass):
    hass.states.async_set("light.lamp", "on", {"brightness": 128, "supported_color_modes": ["brightness"]})
    hass.states.async_set("lock.front", "locked")
    drawn = async_mock_service(hass, "esphome", "desk_screen_render")
    ids = {}
    for name in ("desk-screen", "desk-dial-bottom", "other-device"):
        entry = MockConfigEntry(domain="esphome", data={"device_name": name}, unique_id=name)
        entry.add_to_hass(hass)
        ids[name] = dr.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id,
                                                           identifiers={("esphome", name)}).id
    assert await async_setup_component(hass, "desk_buddy", CONFIG)
    await hass.async_block_till_done()
    return ids, drawn


async def send(hass, device_id, op, entity):
    hass.bus.async_fire("esphome.desk_buddy", {"device_id": device_id, "op": op, "id": card_id(entity), "value": ""})
    await hass.async_block_till_done()


async def test_a_tap_runs_the_action(hass):
    ids, _ = await start(hass)
    off = async_mock_service(hass, "light", "turn_off")
    await send(hass, ids["desk-screen"], "tap", "light.lamp")
    assert [c.data["entity_id"] for c in off] == ["light.lamp"]


@pytest.mark.parametrize("who", ["other-device", None, "made-up"])
async def test_other_devices_are_ignored(hass, who):
    ids, _ = await start(hass)
    off, unlock = async_mock_service(hass, "light", "turn_off"), async_mock_service(hass, "lock", "unlock")
    await send(hass, ids.get(who, who), "tap", "light.lamp")
    await send(hass, ids.get(who, who), "hold", "lock.front")
    assert not off and not unlock


async def test_a_dial_cannot_act_as_the_screen(hass):
    ids, _ = await start(hass)
    unlock = async_mock_service(hass, "lock", "unlock")
    await send(hass, ids["desk-dial-bottom"], "hold", "lock.front")
    await send(hass, ids["desk-screen"], "tap", "lock.front")
    assert not unlock
    await send(hass, ids["desk-screen"], "hold", "lock.front")
    assert len(unlock) == 1


async def test_the_screen_is_drawn_again_when_something_changes(hass):
    ids, drawn = await start(hass)
    await send(hass, ids["desk-screen"], "hello", "light.lamp")
    await settle(hass)
    assert json.loads(drawn[-1].data["payload"])["cards"][0]["s"] == "50%"
    hass.states.async_set("light.lamp", "off", {"supported_color_modes": ["brightness"]})
    await settle(hass)
    assert json.loads(drawn[-1].data["payload"])["cards"][0]["s"] == "Off"


async def test_a_failing_action_does_not_break_the_panel(hass):
    ids, _ = await start(hass)
    await send(hass, ids["desk-screen"], "tap", "light.lamp")  # no light service here
    off = async_mock_service(hass, "light", "turn_off")
    await send(hass, ids["desk-screen"], "tap", "light.lamp")
    assert len(off) == 1


async def test_a_card_that_must_never_be_switched_stops_the_start(hass):
    bad = {"desk_buddy": {"never": ["switch.oven"], "pages": [{"name": "A", "cards": [{"entity": "switch.oven"}]}]}}
    assert not await async_setup_component(hass, "desk_buddy", bad)
