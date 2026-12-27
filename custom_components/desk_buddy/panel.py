"""What the panel shows and what it may do. No Home Assistant imports, so it can be tested on its own.

The devices only ever send a card's id and an operation. Everything that reaches Home Assistant is decided here, from
the cards in the configuration: nothing a device sends can name an entity or an action.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import blake2s
from math import isfinite
from typing import Any

TOGGLE = {"light", "switch", "input_boolean", "fan"}
NUMBER = {"number", "input_number"}
RUN = {"scene", "script", "button", "input_button"}
GUARDED = {"cover", "lock"}  # always a deliberate hold
READ = {"sensor", "binary_sensor", "weather"}
DOMAINS = TOGGLE | NUMBER | RUN | GUARDED | READ | {"climate", "media_player"}

ALL_OFF = "all_off"
AWAY = {"unavailable", "unknown", None}
UNDO_SECONDS = 30
PROPOSAL_SECONDS = 30
PICKER_SECONDS = 8

OPEN_WORDS = {"door", "garage_door", "window", "opening"}


class ConfigProblem(ValueError):
    """The configuration asks for something the panel must not do."""


@dataclass(frozen=True)
class State:
    """The part of a Home Assistant state the panel uses."""

    state: str
    attributes: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Call:
    """One Home Assistant action to run."""

    domain: str
    service: str
    data: dict[str, Any]


@dataclass(frozen=True)
class Card:
    id: str
    entity: str
    name: str | None = None
    hold: bool = False
    read_only: bool = False
    keep_on: bool = False
    confirm: bool = False

    @property
    def domain(self) -> str:
        return ALL_OFF if self.entity == ALL_OFF else self.entity.split(".", 1)[0]


@dataclass(frozen=True)
class Page:
    name: str
    cards: tuple[Card, ...]


def card_id(entity: str) -> str:
    """Stays the same when cards move, so a late tap can't land on another device."""
    return blake2s(entity.encode(), digest_size=5).hexdigest()


def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if isfinite(number) else None


def _tidy(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".")


def build_pages(config: list[dict[str, Any]], never: set[str]) -> tuple[Page, ...]:
    """Turns the configuration into pages, refusing anything the panel must not control."""
    pages = []
    seen: dict[str, Card] = {}
    for page in config:
        cards = []
        for item in page["cards"]:
            if item.get(ALL_OFF):
                entity = ALL_OFF
            else:
                entity = item["entity"]
                domain = entity.split(".", 1)[0]
                if domain not in DOMAINS:
                    raise ConfigProblem(f"{entity}: the panel doesn't support {domain}")
                if entity in never and not item.get("read_only") and domain not in READ:
                    raise ConfigProblem(f"{entity} is in 'never', so it can only be shown with read_only: true")
            card = Card(
                id=card_id(entity),
                entity=entity,
                name=item.get("name"),
                hold=entity == ALL_OFF or bool(item.get("hold")) or entity.split(".", 1)[0] in GUARDED,
                read_only=bool(item.get("read_only")),
                keep_on=bool(item.get("keep_on")),
                confirm=item.get("confirm", entity.split(".", 1)[0] in NUMBER),
            )
            # The same thing on two pages must follow the same rules on both.
            other = seen.setdefault(card.id, card)
            if other.entity != entity:
                raise ConfigProblem(f"{entity} and {other.entity} clash; please report this")
            if (other.hold, other.read_only, other.keep_on, other.confirm) != (
                card.hold, card.read_only, card.keep_on, card.confirm
            ):
                raise ConfigProblem(f"{entity} is on two pages with different settings")
            cards.append(card)
        pages.append(Page(page["name"], tuple(cards)))
    return tuple(pages)


class Panel:
    """The panel's own state: the page, what each dial controls, and changes waiting for a press."""

    def __init__(self, pages: tuple[Page, ...], never: set[str] | None = None, top: str | None = None,
                 bottom: str | None = None) -> None:
        self.pages = pages
        self.never = never or set()
        self.cards = {card.id: card for page in pages for card in page.cards}
        self.page = 0
        self.focus: dict[str, str | None] = {
            "top": card_id(top) if top else None,
            "bottom": card_id(bottom) if bottom else None,
        }
        for role, wanted in self.focus.items():
            if wanted is not None and wanted not in self.cards:
                raise ConfigProblem(f"The {role} dial's start entity isn't on any page")
        self._home = dict(self.focus)
        self._proposals: dict[str, tuple[float, float]] = {}
        self._picker_until = 0.0
        self._undo: tuple[list[Call], float] | None = None

    # ------------------------------------------------------------------ reading

    def entities(self) -> set[str]:
        return {card.entity for card in self.cards.values() if card.entity != ALL_OFF}

    @staticmethod
    def _get(card: Card, states: dict[str, State]) -> State | None:
        found = states.get(card.entity)
        if found is None or found.state == "unavailable":
            return None
        # scenes, scripts and buttons are "unknown" until they're first used
        return None if found.state in AWAY and card.domain not in RUN else found

    def _on(self, card: Card, state: State) -> bool:
        if card.domain == "climate":
            return state.state != "off"
        if card.domain == "media_player":
            return state.state == "playing"
        if card.domain == "cover":
            return state.state != "closed"
        if card.domain == "lock":
            return state.state != "locked"
        return state.state == "on"

    def dial_range(self, card: Card, state: State | None) -> dict[str, float] | None:
        """The value a dial can turn: v, min, max and step. None when there is nothing to turn."""
        if state is None or card.read_only:
            return None
        attributes = state.attributes
        on = state.state == "on"
        if card.domain == "light":
            modes = attributes.get("supported_color_modes") or []
            if not set(modes) - {"onoff", "unknown"}:
                return None
            level = _number(attributes.get("brightness")) or 0
            return {"v": max(1, round(level / 2.55)) if on else 0, "min": 0, "max": 100, "step": 5}
        if card.domain == "fan":
            step = _number(attributes.get("percentage_step"))
            if step is None or "percentage" not in attributes:
                return None
            return {"v": (_number(attributes["percentage"]) or 0) if on else 0, "min": 0, "max": 100,
                    "step": max(step, 1)}
        if card.domain == "media_player":
            level = _number(attributes.get("volume_level"))
            return None if level is None else {"v": round(level * 100), "min": 0, "max": 100, "step": 2}
        if card.domain == "climate":
            value = _number(attributes.get("temperature"))
            if value is None:
                value = _number(attributes.get("target_temp_low"))
            low, high = _number(attributes.get("min_temp")), _number(attributes.get("max_temp"))
            if value is None or low is None or high is None or state.state == "off":
                return None
            return {"v": value, "min": low, "max": high, "step": _number(attributes.get("target_temp_step")) or 1}
        if card.domain in NUMBER:
            value = _number(state.state)
            low, high = _number(attributes.get("min")), _number(attributes.get("max"))
            if value is None or low is None or high is None:
                return None
            return {"v": value, "min": low, "max": high, "step": _number(attributes.get("step")) or 1}
        return None

    def _name(self, card: Card, states: dict[str, State]) -> str:
        if card.entity == ALL_OFF:
            return card.name or "Everything off"
        found = states.get(card.entity)
        return card.name or (found.attributes.get("friendly_name") if found else None) or card.entity

    def _text(self, card: Card, state: State | None, now: float) -> str:
        if card.entity == ALL_OFF:
            return "Tap to undo" if self._undo_ready(now) else "Hold to turn off"
        if state is None:
            return "Not available"
        attributes = state.attributes
        turn = self.dial_range(card, state)
        if card.domain == "climate":
            words = [f"{_tidy(_number(attributes.get('current_temperature')))}°"
                     if _number(attributes.get("current_temperature")) is not None else "", state.state.replace("_", " ")]
            if turn:
                words.insert(1, f"set {_tidy(turn['v'])}°")
            return ", ".join(word for word in words if word)
        if card.domain == "media_player":
            title = attributes.get("media_title")
            return str(title) if title and state.state in {"playing", "paused"} else state.state.capitalize()
        if card.domain == "cover":
            return {"closed": "Closed", "open": "Open"}.get(state.state, state.state.capitalize())
        if card.domain in RUN:
            return "Hold to run" if card.hold else "Tap to run"
        if card.domain == "binary_sensor":
            if attributes.get("device_class") in OPEN_WORDS:
                return "Open" if state.state == "on" else "Closed"
            return "On" if state.state == "on" else "Off"
        if card.domain in NUMBER | {"sensor"}:
            number = _number(state.state)
            unit = attributes.get("unit_of_measurement") or ""
            gap = "" if unit in {"", "%", "°F", "°C"} else " "
            return state.state if number is None else f"{_tidy(number)}{gap}{unit}"
        if turn and self._on(card, state):
            return f"{_tidy(turn['v'])}%"
        return state.state.replace("_", " ").capitalize()

    def _hint(self, card: Card, state: State | None) -> str:
        if state is None or not card.hold or card.read_only:
            return ""
        if card.domain == "cover":
            return {"closed": "Hold to open", "open": "Hold to close"}.get(state.state, "Hold to stop")
        if card.domain == "lock":
            return {"locked": "Hold to unlock", "unlocked": "Hold to lock"}.get(state.state, "")
        if card.domain in TOGGLE:
            return "Hold to switch"
        return ""

    def screen(self, states: dict[str, State], now: float) -> dict[str, Any]:
        """Everything the big screen draws."""
        cards = []
        for card in self.pages[self.page].cards:
            state = self._get(card, states)
            turn = self.dial_range(card, state)
            undo = card.entity == ALL_OFF and self._undo_ready(now)
            live = state is not None or card.entity == ALL_OFF
            cards.append({
                "i": card.id,
                "n": self._name(card, states)[:40],
                "s": self._text(card, state, now)[:60],
                "h": self._hint(card, state),
                "o": int(state is not None and card.domain not in READ | NUMBER | RUN and self._on(card, state)),
                # what a touch does: toggle, hold, run or nothing but choosing it for the dial
                "k": ("" if card.read_only or not live
                      else "run" if undo
                      else "hold" if card.hold
                      else "toggle" if card.domain in TOGGLE | {"media_player"}
                      else "run" if card.domain in RUN else ""),
                "p": round(100 * (turn["v"] - turn["min"]) / (turn["max"] - turn["min"]))
                if turn and turn["max"] > turn["min"] else -1,
                "a": int(live),
                "f": (self.focus["top"] == card.id) + 2 * (self.focus["bottom"] == card.id),
            })
        return {"pages": [page.name[:16] for page in self.pages], "page": self.page, "cards": cards}

    def dial(self, role: str, states: dict[str, State], now: float) -> dict[str, Any]:
        """Everything one dial draws."""
        if role == "bottom" and now < self._picker_until:
            return {"i": "pages", "n": "Page", "s": "Press when done", "u": "", "v": self.page, "min": 0,
                    "max": len(self.pages) - 1, "step": 1, "live": 1, "o": 1,
                    "w": [page.name[:16] for page in self.pages]}
        card = self.cards.get(self.focus[role] or "")
        if card is None:
            return {"i": "", "n": "Desk Buddy", "s": "Hold a card" if role == "top" else "Tap a card", "o": 0}
        state = self._get(card, states)
        turn = self.dial_range(card, state)
        out: dict[str, Any] = {"i": card.id, "n": self._name(card, states)[:28],
                               "s": self._text(card, state, now)[:28],
                               "o": int(state is not None and self._on(card, state))}
        if turn:
            proposed = self._proposal(card, now)
            out |= turn | {
                "u": self._unit(card, state),
                "live": int(card.domain in {"light", "fan", "media_player"} or card.confirm),
            }
            if proposed is not None:
                out |= {"v": proposed, "s": "Press to set", "w8": 1}
        elif card.hold:
            out["s"] = "Hold on the screen"
        return out

    @staticmethod
    def _unit(card: Card, state: State | None) -> str:
        if card.domain == "climate":
            return "°"
        if card.domain in NUMBER:
            return str((state.attributes.get("unit_of_measurement") if state else "") or "")[:6]
        return "%"

    # ------------------------------------------------------------------ timed state

    def _undo_ready(self, now: float) -> bool:
        return self._undo is not None and now < self._undo[1]

    def _proposal(self, card: Card, now: float) -> float | None:
        value, until = self._proposals.get(card.id, (0.0, 0.0))
        return value if now < until else None

    def next_change(self, now: float) -> float | None:
        """Seconds until something shown times out."""
        times = [until for _, until in self._proposals.values()] + [self._picker_until]
        if self._undo:
            times.append(self._undo[1])
        left = [until - now for until in times if until > now]
        return min(left) if left else None

    # ------------------------------------------------------------------ doing

    def handle(self, role: str, op: str, item: str, value: Any, states: dict[str, State], now: float) -> list[Call]:
        """One event from a device. Returns the actions to run; anything unexpected does nothing."""
        if role == "screen":
            return self._screen_event(op, item, states, now)
        if role in self.focus:
            return self._dial_event(role, op, item, value, states, now)
        return []

    def _screen_event(self, op: str, item: str, states: dict[str, State], now: float) -> list[Call]:
        if op == "page":
            if item.isascii() and item.isdigit() and int(item) < len(self.pages):
                self.page = int(item)
            return []
        card = self.cards.get(item)
        if card is None:
            return []
        if op == "select" and card.entity != ALL_OFF:
            self._picker_until = 0
            self.focus["bottom"] = card.id
        elif op == "pin" and card.entity != ALL_OFF:
            self.focus["top"] = card.id
        elif op == "tap":
            if card.entity == ALL_OFF and self._undo_ready(now):
                calls, self._undo = self._undo[0], None
                return calls
            if not card.hold:
                return self._activate(card, states)
        elif op == "hold" and card.hold:
            return self._all_off(states, now) if card.entity == ALL_OFF else self._activate(card, states)
        return []

    def _dial_event(self, role: str, op: str, item: str, value: Any, states: dict[str, State],
                    now: float) -> list[Call]:
        picking = role == "bottom" and now < self._picker_until
        if op == "hold":
            if role == "bottom":
                self._picker_until = 0 if picking else now + PICKER_SECONDS
            else:
                self.focus["top"] = self._home["top"]
            return []
        if picking:
            if op == "set" and item == "pages" and (number := _number(value)) is not None:
                self.page = int(min(max(number, 0), len(self.pages) - 1))
                self._picker_until = now + PICKER_SECONDS
            elif op == "press":
                self._picker_until = 0
            return []
        card = self.cards.get(self.focus[role] or "")
        if card is None or item != card.id:  # the dial was still showing something else
            return []
        state = self._get(card, states)
        if op == "set":
            turn = self.dial_range(card, state)
            number = _number(value)
            if turn is None or number is None:
                return []
            steps = round((min(max(number, turn["min"]), turn["max"]) - turn["min"]) / turn["step"])
            number = min(turn["min"] + steps * turn["step"], turn["max"])
            if card.confirm:
                self._proposals[card.id] = (number, now + PROPOSAL_SECONDS)
                return []
            return self._set(card, state, number)
        if op == "press":
            proposed = self._proposal(card, now)
            if proposed is not None:
                del self._proposals[card.id]
                turn = self.dial_range(card, state)
                if turn is None or not turn["min"] <= proposed <= turn["max"]:
                    return []
                return self._set(card, state, proposed)
            if not card.hold:
                return self._activate(card, states)
        return []

    def _activate(self, card: Card, states: dict[str, State]) -> list[Call]:
        state = self._get(card, states)
        if card.read_only or card.entity in self.never:
            return []
        target = {"entity_id": card.entity}
        if state is None:
            return []
        if card.domain in RUN:
            return [Call(card.domain, "press" if card.domain in {"button", "input_button"} else "turn_on", target)]
        if card.domain in TOGGLE:
            return [Call(card.domain, "turn_off" if state.state == "on" else "turn_on", target)]
        if card.domain == "media_player":
            return [Call("media_player", "media_play_pause", target)]
        if card.domain == "cover":
            service = {"closed": "open_cover", "open": "close_cover"}.get(state.state, "stop_cover")
            return [Call("cover", service, target)]
        if card.domain == "lock" and state.state in {"locked", "unlocked"}:
            return [Call("lock", "unlock" if state.state == "locked" else "lock", target)]
        return []

    def _set(self, card: Card, state: State | None, value: float) -> list[Call]:
        if state is None or card.read_only or card.entity in self.never:
            return []
        target: dict[str, Any] = {"entity_id": card.entity}
        if card.domain == "light":
            if value <= 0:
                return [Call("light", "turn_off", target)]
            return [Call("light", "turn_on", target | {"brightness_pct": round(value)})]
        if card.domain == "fan":
            return [Call("fan", "set_percentage", target | {"percentage": round(value)})]
        if card.domain == "media_player":
            return [Call("media_player", "volume_set", target | {"volume_level": round(value / 100, 2)})]
        if card.domain == "climate":
            if _number(state.attributes.get("temperature")) is not None:
                return [Call("climate", "set_temperature", target | {"temperature": value})]
            low = _number(state.attributes.get("target_temp_low"))
            high = _number(state.attributes.get("target_temp_high"))
            top = _number(state.attributes.get("max_temp"))
            if low is None or high is None or top is None:
                return []
            value = min(value, top - (high - low))  # keep the gap between heating and cooling
            return [Call("climate", "set_temperature",
                         target | {"target_temp_low": value, "target_temp_high": value + high - low})]
        if card.domain in NUMBER:
            return [Call(card.domain, "set_value", target | {"value": value})]
        return []

    def _all_off(self, states: dict[str, State], now: float) -> list[Call]:
        """Every light, switch, fan and player on the pages, except those marked to stay on. Never doors or locks."""
        off, undo = [], []
        for card in self.cards.values():
            state = self._get(card, states)
            if state is None or card.keep_on or card.read_only or card.entity in self.never:
                continue
            target = {"entity_id": card.entity}
            if card.domain in TOGGLE and state.state == "on":
                off.append(Call(card.domain, "turn_off", target))
                undo.append(Call(card.domain, "turn_on", target))
            elif card.domain == "media_player" and state.state == "playing":
                off.append(Call("media_player", "media_pause", target))
                undo.append(Call("media_player", "media_play", target))
        self._undo = (undo, now + UNDO_SECONDS) if undo else None
        return off
