"""The panel's rules: what each card shows, what a touch or turn may do, and what is always refused."""

import importlib.util
import sys
from pathlib import Path

import pytest

PATH = Path(__file__).parents[1] / "custom_components/desk_buddy/panel.py"
SPEC = importlib.util.spec_from_file_location("panel", PATH)
P = importlib.util.module_from_spec(SPEC)
sys.modules["panel"] = P
SPEC.loader.exec_module(P)
S, Call, cid = P.State, P.Call, P.card_id

PAGES = [
    {"name": "Home", "cards": [{"entity": "light.lamp", "name": "Lamp"}, {"entity": "switch.heater", "keep_on": True},
                               {"entity": "cover.garage"}, {"entity": "lock.front"}, {"all_off": True},
                               {"entity": "climate.hall"}, {"entity": "media_player.desk"}]},
    {"name": "Smoker", "cards": [{"entity": "number.pit"}, {"entity": "sensor.pit"}, {"entity": "scene.movie"},
                                 {"entity": "switch.porch", "read_only": True}, {"entity": "switch.plain"}]},
]
STATES = {
    "light.lamp": S("on", {"brightness": 128, "supported_color_modes": ["brightness"]}),
    "switch.heater": S("on"), "switch.porch": S("on"), "switch.plain": S("on"),
    "cover.garage": S("closed", {"device_class": "garage"}), "lock.front": S("locked"),
    "climate.hall": S("heat", {"temperature": 68, "current_temperature": 66.4, "min_temp": 45, "max_temp": 90}),
    "media_player.desk": S("playing", {"volume_level": 0.3, "media_title": "A song"}),
    "number.pit": S("225", {"min": 150, "max": 500, "step": 5, "unit_of_measurement": "°F"}),
    "sensor.pit": S("223.4", {"unit_of_measurement": "°F"}), "scene.movie": S("unknown"),
}


@pytest.fixture
def panel():
    never = {"switch.porch"}
    return P.Panel(P.build_pages(PAGES, never), never)


def screen(panel, op, entity, now=0, states=STATES):
    return panel.handle("screen", op, cid(entity), None, states, now)


def dial(panel, op, entity, value=None, now=0, role="bottom", states=STATES):
    return panel.handle(role, op, cid(entity), value, states, now)


def test_tap_toggles(panel):
    assert screen(panel, "tap", "light.lamp") == [Call("light", "turn_off", {"entity_id": "light.lamp"})]


@pytest.mark.parametrize("entity,service", [("cover.garage", "open_cover"), ("lock.front", "unlock")])
def test_doors_and_locks_need_a_hold(panel, entity, service):
    assert screen(panel, "tap", entity) == []
    screen(panel, "select", entity)
    assert dial(panel, "press", entity) == []
    assert screen(panel, "hold", entity) == [Call(entity.split(".")[0], service, {"entity_id": entity})]


def test_hold_cannot_be_turned_off_in_the_configuration():
    page = P.build_pages([{"name": "A", "cards": [{"entity": "lock.front", "hold": False}]}], set())
    assert page[0].cards[0].hold


@pytest.mark.parametrize("entity", ["valve.main", "water_heater.tank", "siren.hall", "alarm_control_panel.home"])
def test_unsupported_things_are_refused(entity):
    with pytest.raises(P.ConfigProblem):
        P.build_pages([{"name": "A", "cards": [{"entity": entity}]}], set())


def test_never_is_refused_unless_read_only(panel):
    with pytest.raises(P.ConfigProblem):
        P.build_pages([{"name": "A", "cards": [{"entity": "switch.oven"}]}], {"switch.oven"})
    for op in ("tap", "hold"):
        assert screen(panel, op, "switch.porch") == []


def test_everything_off_and_undo(panel):
    assert screen(panel, "tap", "all_off") == []
    off = {(c.data["entity_id"], c.service) for c in screen(panel, "hold", "all_off", 10)}
    assert off == {("light.lamp", "turn_off"), ("switch.plain", "turn_off"), ("media_player.desk", "media_pause")}
    undo = {(c.data["entity_id"], c.service) for c in screen(panel, "tap", "all_off", 20)}
    assert undo == {("light.lamp", "turn_on"), ("switch.plain", "turn_on"), ("media_player.desk", "media_play")}
    assert screen(panel, "tap", "all_off", 21) == []


def test_undo_runs_out(panel):
    screen(panel, "hold", "all_off", 10)
    assert screen(panel, "tap", "all_off", 10 + P.UNDO_SECONDS) == []


def test_dial_follows_the_chosen_card(panel):
    assert dial(panel, "set", "light.lamp", "75") == []
    screen(panel, "select", "light.lamp")
    assert dial(panel, "set", "light.lamp", "75") == [
        Call("light", "turn_on", {"entity_id": "light.lamp", "brightness_pct": 75})]
    screen(panel, "select", "media_player.desk")
    assert dial(panel, "set", "light.lamp", "10") == []  # late turn for the last card


def test_top_dial_is_pinned_and_let_go(panel):
    screen(panel, "pin", "climate.hall")
    screen(panel, "select", "light.lamp")
    assert dial(panel, "set", "climate.hall", "70", role="top") == [
        Call("climate", "set_temperature", {"entity_id": "climate.hall", "temperature": 70})]
    dial(panel, "hold", "climate.hall", role="top")
    assert panel.focus["top"] is None


def test_smoker_is_proposed_then_set(panel):
    screen(panel, "select", "number.pit")
    assert dial(panel, "set", "number.pit", "251", 0) == []
    assert panel.dial("bottom", STATES, 1)["s"] == "Press to set"
    assert dial(panel, "press", "number.pit", now=2) == [
        Call("number", "set_value", {"entity_id": "number.pit", "value": 250})]
    assert dial(panel, "press", "number.pit", now=3) == []


def test_old_proposal_is_dropped(panel):
    screen(panel, "select", "number.pit")
    dial(panel, "set", "number.pit", "300", 0)
    assert dial(panel, "press", "number.pit", now=P.PROPOSAL_SECONDS) == []


@pytest.mark.parametrize("sent,used", [("9999", 500), ("-5", 150)])
def test_values_stay_in_range(panel, sent, used):
    screen(panel, "select", "number.pit")
    dial(panel, "set", "number.pit", sent)
    assert dial(panel, "press", "number.pit")[0].data["value"] == used


@pytest.mark.parametrize("bad", ["nan", "inf", "", None, "abc", {}])
def test_bad_values_do_nothing(panel, bad):
    screen(panel, "select", "light.lamp")
    assert dial(panel, "set", "light.lamp", bad) == []


def test_heat_cool_keeps_its_gap(panel):
    states = STATES | {"climate.hall": S("heat_cool", {"temperature": None, "target_temp_low": 66,
                                                       "target_temp_high": 74, "min_temp": 45, "max_temp": 90})}
    screen(panel, "select", "climate.hall")
    data = dial(panel, "set", "climate.hall", "89", states=states)[0].data
    assert (data["target_temp_low"], data["target_temp_high"]) == (82, 90)


def test_page_picker(panel):
    dial(panel, "hold", "light.lamp", now=0)
    assert panel.dial("bottom", STATES, 1)["w"] == ["Home", "Smoker"]
    panel.handle("bottom", "set", "pages", "1", STATES, 1)
    assert panel.page == 1
    dial(panel, "press", "light.lamp", now=2)
    assert "w" not in panel.dial("bottom", STATES, 3)


@pytest.mark.parametrize("item", ["9", "-1", "x", "²", ""])
def test_bad_page_is_ignored(panel, item):
    panel.handle("screen", "page", item, None, STATES, 0)
    assert panel.page == 0


def test_unavailable_does_nothing(panel):
    states = STATES | {"cover.garage": S("unavailable"), "light.lamp": S("unavailable")}
    assert screen(panel, "hold", "cover.garage", states=states) == []
    assert screen(panel, "tap", "light.lamp", states=states) == []
    card = panel.screen(states, 0)["cards"][0]
    assert (card["a"], card["k"], card["s"]) == (0, "", "Not available")


def test_unknown_senders_and_cards_do_nothing(panel):
    assert panel.handle("other", "tap", cid("light.lamp"), None, STATES, 0) == []
    assert screen(panel, "tap", "light.not_here") == []
    assert screen(panel, "launch", "light.lamp") == []


def test_a_scene_runs_before_its_first_use(panel):
    assert screen(panel, "tap", "scene.movie") == [Call("scene", "turn_on", {"entity_id": "scene.movie"})]
    panel.page = 1
    assert {c["n"]: c for c in panel.screen(STATES, 0)["cards"]}["scene.movie"]["s"] == "Tap to run"


def test_text(panel):
    cards = {c["n"]: c for c in panel.screen(STATES, 0)["cards"]}
    assert cards["Lamp"]["s"] == "50%" and cards["Lamp"]["p"] == 50
    assert cards["climate.hall"]["s"] == "66.4°, set 68°, heat"
    assert cards["cover.garage"]["h"] == "Hold to open"


def test_two_pages_must_agree():
    with pytest.raises(P.ConfigProblem):
        P.build_pages([{"name": "A", "cards": [{"entity": "switch.a", "hold": True}]},
                       {"name": "B", "cards": [{"entity": "switch.a"}]}], set())
