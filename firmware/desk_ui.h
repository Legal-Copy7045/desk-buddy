// Desk Buddy: what the screen and the dials draw, and what a touch or a turn sends. Home Assistant sends each device
// one JSON drawing; the devices send back only a card's id and an operation (custom_components/desk_buddy/panel.py
// decides what that may do).
#pragma once

#include <algorithm>
#include <cmath>
#include <functional>
#include <string>
#include <vector>
#include "esphome/components/json/json_util.h"
#include "esphome/core/hal.h"
#include "lvgl.h"

namespace desk {

using esphome::millis;

constexpr uint32_t GROUND = 0x14161A, CARD = 0x22252B, CARD_ON = 0x3A3324, TEXT = 0xF2F0EC, MUTED = 0xA7AAB1,
                   CORAL = 0xFF7F6B, BLUE = 0x6BB6FF, AMBER = 0xF2B84B, TRACK = 0x3A3E46;
constexpr uint32_t HOLD_MS = 1500, PIN_MS = 700, QUIET_MS = 400, LIVE_MS = 200, TURNING_MS = 1500;

// Set by the YAML: sends an esphome.desk_buddy event (operation, card id, value).
inline std::function<void(std::string, std::string, std::string)> send;
// The screen is dimmed: the first touch or turn only wakes it.
inline bool asleep = false;
inline std::function<void()> wake;

struct Fonts {
  const lv_font_t *small, *normal, *large, *huge;
};
inline Fonts fonts;

inline void text(lv_obj_t *label, const std::string &value) {
  const char *now = lv_label_get_text(label);
  if (now == nullptr || value != now) lv_label_set_text(label, value.c_str());
}
inline void shown(lv_obj_t *o, bool on) {
  lv_obj_set_hidden(o, !on);
}
inline lv_obj_t *box(lv_obj_t *parent, int x, int y, int w, int h, uint32_t colour, int radius) {
  lv_obj_t *o = lv_obj_create(parent);
  lv_obj_remove_style_all(o);
  lv_obj_set_pos(o, x, y);
  lv_obj_set_size(o, w, h);
  lv_obj_set_style_bg_color(o, lv_color_hex(colour), 0);
  lv_obj_set_style_bg_opa(o, LV_OPA_COVER, 0);
  lv_obj_set_style_radius(o, radius, 0);
  lv_obj_set_scrollable(o, false);
  return o;
}
inline lv_obj_t *label(lv_obj_t *parent, const lv_font_t *font, uint32_t colour, int width, lv_text_align_t align) {
  lv_obj_t *o = lv_label_create(parent);
  lv_obj_set_style_text_font(o, font, 0);
  lv_obj_set_style_text_color(o, lv_color_hex(colour), 0);
  lv_obj_set_style_text_align(o, align, 0);
  lv_label_set_long_mode(o, LV_LABEL_LONG_DOT);
  lv_obj_set_width(o, width);
  lv_obj_set_height(o, lv_font_get_line_height(font));
  lv_label_set_text(o, "");
  return o;
}

// ---------------------------------------------------------------------------------------------------- the 7" screen

struct ScreenUi {
  static constexpr int RAIL = 150, HEAD = 64, COLS = 4, GAP = 12, W = 1024, H = 600, MAX_CARDS = 24, MAX_PAGES = 20;
  static constexpr int CARD_W = (W - RAIL - GAP * (COLS + 1)) / COLS, CARD_H = (H - HEAD - GAP * 3) / 3;

  struct Slot {
    lv_obj_t *card, *name, *state, *hint, *bar, *fill, *toggle, *hold;
    std::string id, kind;
  };
  struct Tab {
    lv_obj_t *button, *name;
  };

  std::vector<Slot> slots;
  std::vector<Tab> tabs;
  lv_obj_t *rail, *grid, *title, *clock, *link;
  int page = -1;

  // The touch in progress. The id is kept from the first contact, so a redraw can't change what it acts on.
  std::string held_id, held_kind;
  uint32_t held_since = 0;
  bool done = false, waking = false;

  void build(lv_obj_t *root) {
    lv_obj_set_style_bg_color(root, lv_color_hex(GROUND), 0);
    lv_obj_set_scrollable(root, false);
    rail = box(root, 0, 0, RAIL, H, 0x0F1114, 0);
    lv_obj_set_scrollable(rail, true);
    lv_obj_set_scroll_dir(rail, LV_DIR_VER);
    lv_obj_set_scrollbar_mode(rail, LV_SCROLLBAR_MODE_AUTO);
    title = label(root, fonts.large, TEXT, 420, LV_TEXT_ALIGN_LEFT);
    lv_obj_set_pos(title, RAIL + GAP, 16);
    link = label(root, fonts.normal, CORAL, 260, LV_TEXT_ALIGN_RIGHT);
    lv_obj_set_pos(link, W - 420, 22);
    clock = label(root, fonts.large, MUTED, 140, LV_TEXT_ALIGN_RIGHT);
    lv_obj_set_pos(clock, W - 140 - GAP, 16);
    grid = box(root, RAIL, HEAD, W - RAIL, H - HEAD, GROUND, 0);
    lv_obj_set_scrollable(grid, true);
    lv_obj_set_scroll_dir(grid, LV_DIR_VER);
    lv_obj_set_style_pad_bottom(grid, GAP, 0);
    text(link, "Waiting for Home Assistant");
  }

  void add_tab() {
    int n = tabs.size();
    Tab t;
    t.button = box(rail, 8, 8 + n * 72, RAIL - 16, 64, 0x0F1114, 14);
    lv_obj_set_clickable(t.button, true);
    t.name = label(t.button, fonts.normal, MUTED, RAIL - 36, LV_TEXT_ALIGN_LEFT);
    lv_obj_align(t.name, LV_ALIGN_LEFT_MID, 12, 0);
    lv_obj_set_user_data(t.button, reinterpret_cast<void *>(static_cast<intptr_t>(n)));
    lv_obj_add_event_cb(t.button, [](lv_event_t *e) {
      auto *self = static_cast<ScreenUi *>(lv_event_get_user_data(e));
      if (lv_event_get_code(e) == LV_EVENT_PRESSED) {
        self->waking = asleep;
        wake();
      } else if (lv_event_get_code(e) == LV_EVENT_CLICKED && !self->waking) {
        auto n = reinterpret_cast<intptr_t>(lv_obj_get_user_data(static_cast<lv_obj_t *>(lv_event_get_current_target(e))));
        send("page", std::to_string(n), "");
      }
    }, LV_EVENT_ALL, this);
    tabs.push_back(t);
  }

  void add_slot() {
    int n = slots.size();
    Slot s;
    s.card = box(grid, GAP + (n % COLS) * (CARD_W + GAP), (n / COLS) * (CARD_H + GAP), CARD_W, CARD_H, CARD, 18);
    lv_obj_set_clickable(s.card, true);
    lv_obj_set_style_clip_corner(s.card, true, 0);
    s.hold = box(s.card, 0, 0, 0, CARD_H, 0x6B4A22, 0);
    lv_obj_set_clickable(s.hold, false);
    s.name = label(s.card, fonts.normal, TEXT, CARD_W - 28, LV_TEXT_ALIGN_LEFT);
    lv_obj_set_pos(s.name, 14, 14);
    s.state = label(s.card, fonts.normal, MUTED, CARD_W - 28, LV_TEXT_ALIGN_LEFT);
    lv_obj_set_pos(s.state, 14, 44);
    s.hint = label(s.card, fonts.normal, AMBER, CARD_W - 28, LV_TEXT_ALIGN_LEFT);
    lv_obj_align(s.hint, LV_ALIGN_BOTTOM_LEFT, 14, -20);
    // The right half of the lower strip is the switch: a big target, with the pill drawn in it.
    s.toggle = box(s.card, CARD_W - 104, CARD_H - 84, 104, 72, CARD, 0);
    lv_obj_set_style_bg_opa(s.toggle, LV_OPA_TRANSP, 0);
    lv_obj_set_clickable(s.toggle, true);
    lv_obj_t *pill = box(s.toggle, 22, 18, 68, 38, TRACK, 19);
    lv_obj_t *knob = box(pill, 4, 4, 30, 30, TEXT, 15);
    lv_obj_set_clickable(pill, false);
    lv_obj_set_clickable(knob, false);
    s.bar = box(s.card, 0, CARD_H - 6, CARD_W, 6, TRACK, 0);
    s.fill = box(s.bar, 0, 0, 0, 6, AMBER, 0);
    lv_obj_set_clickable(s.bar, false);
    lv_obj_set_clickable(s.fill, false);
    void *index = reinterpret_cast<void *>(static_cast<intptr_t>(n));
    lv_obj_set_user_data(s.card, index);
    lv_obj_set_user_data(s.toggle, index);
    lv_obj_add_event_cb(s.card, [](lv_event_t *e) { static_cast<ScreenUi *>(lv_event_get_user_data(e))->touch(e, false); },
                        LV_EVENT_ALL, this);
    lv_obj_add_event_cb(s.toggle, [](lv_event_t *e) { static_cast<ScreenUi *>(lv_event_get_user_data(e))->touch(e, true); },
                        LV_EVENT_ALL, this);
    slots.push_back(s);
  }

  void touch(lv_event_t *e, bool on_toggle) {
    auto *o = static_cast<lv_obj_t *>(lv_event_get_current_target(e));
    if (lv_event_get_target(e) != o) return;
    Slot &s = slots[reinterpret_cast<intptr_t>(lv_obj_get_user_data(o))];
    switch (lv_event_get_code(e)) {
      case LV_EVENT_PRESSED:
        held_id = s.id;
        held_kind = s.kind;
        held_since = millis();
        done = false;
        waking = asleep;
        wake();
        break;
      case LV_EVENT_PRESSING: {
        if (done || waking || held_id != s.id) break;
        if (lv_indev_get_scroll_obj(lv_indev_active()) != nullptr) {
          done = true;
          lv_obj_set_width(s.hold, 0);
          break;
        }
        uint32_t t = millis() - held_since;
        if (held_kind == "hold") {
          lv_obj_set_width(s.hold, CARD_W * std::min(t, HOLD_MS) / HOLD_MS);
          if (t >= HOLD_MS) {
            done = true;
            lv_obj_set_width(s.hold, 0);
            send("hold", held_id, "");
          }
        } else if (!on_toggle && t >= PIN_MS) {
          done = true;
          send("pin", held_id, "");
        }
        break;
      }
      case LV_EVENT_CLICKED:  // not sent after a scroll
        if (!done && !waking && held_id == s.id) {
          if (on_toggle || held_kind == "run") send("tap", held_id, "");
          else send("select", held_id, "");
        }
        break;
      case LV_EVENT_RELEASED:
      case LV_EVENT_PRESS_LOST:
        lv_obj_set_width(s.hold, 0);
        break;
      default:
        break;
    }
  }

  void render(const std::string &payload) {
    esphome::json::parse_json(payload, [this](JsonObject root) -> bool {
      JsonArray pages = root["pages"], cards = root["cards"];
      size_t n = std::min<size_t>(pages.size(), MAX_PAGES);
      int now = root["page"] | 0;
      while (tabs.size() < n) add_tab();
      for (size_t i = 0; i < tabs.size(); i++) {
        shown(tabs[i].button, i < n);
        if (i >= n) continue;
        text(tabs[i].name, pages[i] | "");
        bool here = static_cast<int>(i) == now;
        lv_obj_set_style_bg_color(tabs[i].button, lv_color_hex(here ? TRACK : 0x0F1114), 0);
        lv_obj_set_style_text_color(tabs[i].name, lv_color_hex(here ? TEXT : MUTED), 0);
        if (here) text(title, pages[i] | "");
      }
      if (now != page) {
        page = now;
        lv_obj_scroll_to_y(grid, 0, LV_ANIM_OFF);
        if (now < static_cast<int>(n)) lv_obj_scroll_to_view(tabs[now].button, LV_ANIM_OFF);
      }
      n = std::min<size_t>(cards.size(), MAX_CARDS);
      while (slots.size() < n) add_slot();
      for (size_t i = 0; i < slots.size(); i++) {
        shown(slots[i].card, i < n);
        if (i < n) draw(slots[i], cards[i]);
        else slots[i].id = slots[i].kind = "";
      }
      return true;
    });
  }

  void draw(Slot &s, JsonObject c) {
    s.id = c["i"] | "";
    s.kind = c["k"] | "";
    bool on = c["o"] | 0, live = c["a"] | 0;
    int level = c["p"] | -1, focus = c["f"] | 0;
    text(s.name, c["n"] | "");
    text(s.state, c["s"] | "");
    text(s.hint, c["h"] | "");
    lv_obj_set_style_bg_color(s.card, lv_color_hex(on ? CARD_ON : CARD), 0);
    lv_obj_set_style_text_color(s.name, lv_color_hex(live ? TEXT : MUTED), 0);
    lv_obj_set_style_text_color(s.state, lv_color_hex(on ? AMBER : MUTED), 0);
    shown(s.toggle, s.kind == "toggle");
    lv_obj_t *pill = lv_obj_get_child(s.toggle, 0);
    lv_obj_set_style_bg_color(pill, lv_color_hex(on ? AMBER : TRACK), 0);
    lv_obj_set_x(lv_obj_get_child(pill, 0), on ? 34 : 4);
    shown(s.bar, level >= 0);
    if (level >= 0) lv_obj_set_width(s.fill, CARD_W * std::min(level, 100) / 100);
    // Coral edge: the top dial has it. Blue edge: the bottom dial.
    lv_obj_set_style_outline_width(s.card, focus ? 3 : 0, 0);
    lv_obj_set_style_outline_pad(s.card, -3, 0);
    lv_obj_set_style_outline_color(s.card, lv_color_hex(focus & 2 ? BLUE : CORAL), 0);
  }

  void linked(bool yes) { text(link, yes ? "" : "No Home Assistant"); }
};
inline ScreenUi screen;

// ------------------------------------------------------------------------------------------------------- one dial

#if LV_USE_ARC  // only the dials build in the arc
struct DialUi {
  lv_obj_t *arc, *name, *value, *state, *offline;
  std::string id, unit;
  std::vector<std::string> words;
  float v = 0, min = 0, max = 0, step = 1;
  bool turns = false, live = false, dirty = false, late = false;
  uint32_t turned = 0, sent = 0, colour = BLUE;

  void build(lv_obj_t *root, uint32_t accent) {
    colour = accent;
    lv_obj_set_style_bg_color(root, lv_color_hex(0x000000), 0);
    lv_obj_set_scrollable(root, false);
    arc = lv_arc_create(root);
    lv_obj_set_size(arc, 340, 340);
    lv_obj_center(arc);
    lv_arc_set_rotation(arc, 135);
    lv_arc_set_bg_angles(arc, 0, 270);
    lv_arc_set_range(arc, 0, 1000);
    lv_obj_remove_style(arc, nullptr, LV_PART_KNOB);
    lv_obj_set_clickable(arc, false);
    lv_obj_set_style_arc_width(arc, 16, LV_PART_MAIN);
    lv_obj_set_style_arc_width(arc, 16, LV_PART_INDICATOR);
    lv_obj_set_style_arc_color(arc, lv_color_hex(TRACK), LV_PART_MAIN);
    lv_obj_set_style_arc_color(arc, lv_color_hex(colour), LV_PART_INDICATOR);
    name = label(root, fonts.normal, MUTED, 220, LV_TEXT_ALIGN_CENTER);
    lv_obj_align(name, LV_ALIGN_CENTER, 0, -84);
    value = label(root, fonts.huge, TEXT, 280, LV_TEXT_ALIGN_CENTER);
    lv_obj_align(value, LV_ALIGN_CENTER, 0, -8);
    state = label(root, fonts.normal, MUTED, 230, LV_TEXT_ALIGN_CENTER);
    lv_obj_align(state, LV_ALIGN_CENTER, 0, 66);
    offline = label(root, fonts.small, CORAL, 170, LV_TEXT_ALIGN_CENTER);
    lv_obj_align(offline, LV_ALIGN_CENTER, 0, 118);
    text(name, "Desk Buddy");
    text(offline, "Waiting");
    paint();
  }

  std::string words_for_value() const {
    if (!turns) return "";
    size_t n = static_cast<size_t>(std::max(0.0f, v));
    if (n < words.size()) return words[n];
    char out[24];
    snprintf(out, sizeof(out), std::fabs(v - std::round(v)) < 0.05f ? "%.0f" : "%.1f", v);
    return out + unit;
  }

  void paint() {
    std::string big = words_for_value();
    const lv_font_t *font = !words.empty() || big.size() > 7 ? fonts.large : fonts.huge;  // huge has only digits
    lv_obj_set_style_text_font(value, font, 0);
    lv_obj_set_height(value, lv_font_get_line_height(font));
    text(value, big);
    lv_arc_set_value(arc, turns && max > min ? static_cast<int>(1000 * (v - min) / (max - min)) : 0);
  }

  void render(const std::string &payload) {
    esphome::json::parse_json(payload, [this](JsonObject c) -> bool {
      std::string next = c["i"] | "";
      bool same = next == id;
      if (!same) dirty = false;
      id = next;
      turns = c["v"].is<float>() || c["v"].is<int>();
      if (turns) {
        min = c["min"] | 0.0f;
        max = c["max"] | 100.0f;
        step = std::max(c["step"] | 1.0f, 0.01f);
        live = c["live"] | 0;
        unit = c["u"] | "";
        // While it's being turned, the dial's own value wins over a late answer.
        if (!same || (!dirty && millis() - turned > TURNING_MS)) v = c["v"] | 0.0f;
      }
      words.clear();
      for (JsonVariant w : c["w"].as<JsonArray>()) words.push_back(w | "");
      text(name, c["n"] | "");
      text(state, c["s"] | "");
      bool waiting = c["w8"] | 0;
      lv_obj_set_style_text_color(state, lv_color_hex(waiting ? AMBER : MUTED), 0);
      lv_obj_set_style_arc_color(arc, lv_color_hex(waiting ? AMBER : colour), LV_PART_INDICATOR);
      paint();
      return true;
    });
  }

  void turn(int clicks) {
    if (asleep) return wake();
    wake();
    if (!turns || clicks == 0) return;
    v = std::clamp(v + clicks * step, min, max);
    turned = millis();
    dirty = true;
    paint();
  }

  // Every 50 ms: lights and volume follow the dial as it turns; the rest is sent once it stops.
  void tick() {
    if (dirty && ((live && millis() - sent >= LIVE_MS) || millis() - turned >= QUIET_MS)) flush();
  }

  void flush() {
    if (!dirty) return;
    dirty = false;
    sent = millis();
    char out[24];
    snprintf(out, sizeof(out), "%.2f", v);
    send("set", id, out);
  }

  void press() {
    if (asleep) return wake();
    wake();
    flush();
    send("press", id, "");
  }
  void hold() {
    if (asleep) return wake();
    wake();
    send("hold", id, "");
  }
  void linked(bool yes) { text(offline, yes ? "" : "No Home Assistant"); }
};
inline DialUi dial;
#endif

}  // namespace desk
