"""
Pokémon-Style Pixel-Art Avatar Engine & Marvel (MCU + Comics) Roster for ULTRON (`core/pixel_avatars.py`).

Supports 4 selectable Pokémon pixel-art presentation modes:
  • `gen5`  — Pokémon Black/White (DS): 64x64 full-body articulated battle sprite
              with multi-part breathing/bobbing, cape wave, blinking, lip/visor
              speech sync, elemental particles, and selective dark outlines.
  • `gen3`  — Pokémon FireRed/Emerald (GBA): 16-bit RGB555 quantized palette,
              2x2 Bayer dithering, stepped 8-FPS retro animation, GBA battle grass/tech
              pedestal, and classic GBA status plate (`NAME  Lv99  HP [||||||]`).
  • `pmd`   — Pokémon Mystery Dungeon: 56x56 high-detail expressive bust portrait
              inside a classic beveled PMD dialogue frame with real-time pixel
              jaw/mouth/visor lip-sync, eye blinks, and state emotion badges.
  • `combo` — Arena Completa ("Todos"): Gen-5 articulated battle sprite on a Gen-3
              retro battle pedestal + live Mystery Dungeon expressive portrait box!

Also includes an on-demand Custom Marvel Character Generator (`generate_custom_marvel_character`)
that synthesizes new MCU / Comic characters (e.g. Venom, Black Panther, Ghost Rider,
Magneto, Hulk, Daredevil, Cyclops, Silver Surfer) into persistent pixel blueprints
and exports crisp nearest-neighbor PNGs / spritesheets.
"""
from __future__ import annotations

import json
import math
import re
import threading
import time
from pathlib import Path
from typing import Any, Optional

import numpy as np

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)

PIXEL_STYLES = ("combo", "gen5", "gen3", "pmd")
PIXEL_STYLE_LABELS = {
    "combo": "TODOS (Sprite Animado + Arena GBA + Retrato PMD)",
    "gen5": "Pokémon Black/White (Gen 5 · Corpo Inteiro Animado)",
    "gen3": "Pokémon GBA FireRed/Emerald (Gen 3 · 16-bit Retrô)",
    "pmd": "Pokémon Mystery Dungeon (Retrato Expressivo + Lip-Sync)",
}


def _get_base_dir() -> Path:
    import sys
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


BASE_DIR = _get_base_dir()
CUSTOM_AVATARS_FILE = BASE_DIR / "config" / "custom_pixel_avatars.json"
EXPORT_DIR = BASE_DIR / "downloads" / "pixel_avatars"


def _hex_rgba(hex_str: str, alpha: int = 255) -> tuple[int, int, int, int]:
    s = (hex_str or "#888888").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        return (140, 140, 140, alpha)
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), alpha)


def _shade(rgba: tuple[int, int, int, int], factor: float) -> tuple[int, int, int, int]:
    r, g, b, a = rgba
    if factor >= 1.0:
        t = min(1.0, factor - 1.0)
        return (
            min(255, int(r + (255 - r) * t * 0.65)),
            min(255, int(g + (255 - g) * t * 0.65)),
            min(255, int(b + (255 - b) * t * 0.65)),
            a,
        )
    return (
        max(0, int(r * factor)),
        max(0, int(g * factor)),
        max(0, int(b * factor)),
        a,
    )


# ── Built-in 14 Iconic Marvel (MCU + HQ) Character Blueprints ────────────────

BUILTIN_CHARACTERS: dict[str, dict[str, Any]] = {
    "ultron_mcu": {
        "id": "ultron_mcu",
        "name": "ULTRON PRIME",
        "universe": "MCU · Era de Ultron",
        "types": ["AÇO", "SOMBRIO"],
        "level": 99,
        "primary": "#6e7888",
        "secondary": "#373e4a",
        "trim": "#a7b4c8",
        "skin": "#4c5462",
        "eyes": "#ff2a4b",
        "glow": "#ff1e42",
        "headgear": "ultron_crest",
        "eyes_style": "angry_visor",
        "mouth_style": "ultron_grille",
        "chest_emblem": "ultron_core",
        "cape": None,
        "back_prop": None,
        "left_prop": "energy_orb",
        "right_prop": "claws_tech",
        "aura": "crimson_sparks",
        "shoulders": "armored",
    },
    "ultron_hq": {
        "id": "ultron_hq",
        "name": "ULTRON-6",
        "universe": "HQ Clássico · Earth-616",
        "types": ["AÇO", "ELÉTRICO"],
        "level": 99,
        "primary": "#b8c7db",
        "secondary": "#6d7d94",
        "trim": "#e6effa",
        "skin": "#b8c7db",
        "eyes": "#ff2200",
        "glow": "#ff3b14",
        "headgear": "classic_antennae",
        "eyes_style": "classic_ultron",
        "mouth_style": "classic_ultron_maw",
        "chest_emblem": "rib_reactor",
        "cape": "#8c192b",
        "back_prop": None,
        "left_prop": "ray_blast",
        "right_prop": "ray_blast",
        "aura": "crimson_sparks",
        "shoulders": "round_pads",
    },
    "friday_holo": {
        "id": "friday_holo",
        "name": "F.R.I.D.A.Y.",
        "universe": "MCU / HQ · Matriz Jocasta",
        "types": ["PSÍQUICO", "AÇO"],
        "level": 98,
        "primary": "#9a4ef2",
        "secondary": "#4c1d8f",
        "trim": "#e0b8ff",
        "skin": "#c9a6f5",
        "eyes": "#f4d4ff",
        "glow": "#b55cff",
        "headgear": "sleek_tiara_ai",
        "eyes_style": "noble_eyes",
        "mouth_style": "human_noble",
        "chest_emblem": "diamond_core",
        "cape": None,
        "back_prop": "holo_wings",
        "left_prop": "energy_orb",
        "right_prop": None,
        "aura": "violet_data",
        "shoulders": "sleek",
        "hair": "#6a24bd",
    },
    "vision": {
        "id": "vision",
        "name": "VISÃO",
        "universe": "MCU / HQ · Vingadores",
        "types": ["PSÍQUICO", "VOADOR"],
        "level": 95,
        "primary": "#1d7a5f",
        "secondary": "#114d3c",
        "trim": "#f2c94c",
        "skin": "#b82547",
        "eyes": "#7ef9ff",
        "glow": "#ffe652",
        "headgear": "mind_stone",
        "eyes_style": "hero_eyes",
        "mouth_style": "human_calm",
        "chest_emblem": "solar_diamond",
        "cape": "#f2c12e",
        "back_prop": None,
        "left_prop": None,
        "right_prop": None,
        "aura": "solar_gold",
        "shoulders": "cape_clasp",
    },
    "iron_man": {
        "id": "iron_man",
        "name": "HOMEM DE FERRO",
        "universe": "MCU · Mark LXXXV",
        "types": ["AÇO", "FOGO"],
        "level": 99,
        "primary": "#c91e2c",
        "secondary": "#7d101b",
        "trim": "#f0c03c",
        "skin": "#f0c03c",
        "eyes": "#75f4ff",
        "glow": "#5cebff",
        "headgear": "iron_faceplate",
        "eyes_style": "visor_slits",
        "mouth_style": "iron_jaw_slit",
        "chest_emblem": "arc_reactor",
        "cape": None,
        "back_prop": None,
        "left_prop": "repulsor",
        "right_prop": "repulsor",
        "aura": "arc_blue",
        "shoulders": "armored",
    },
    "captain_america": {
        "id": "captain_america",
        "name": "CAPITÃO AMÉRICA",
        "universe": "MCU / HQ · Primeiro Vingador",
        "types": ["LUTADOR", "AÇO"],
        "level": 96,
        "primary": "#1f4e9e",
        "secondary": "#b82028",
        "trim": "#eef3fa",
        "skin": "#f2bfa0",
        "eyes": "#52b4ff",
        "glow": "#7ec8ff",
        "headgear": "cap_helmet",
        "eyes_style": "hero_eyes",
        "mouth_style": "human_calm",
        "chest_emblem": "white_star",
        "cape": None,
        "back_prop": None,
        "left_prop": "cap_shield",
        "right_prop": None,
        "aura": "patriot_stars",
        "shoulders": "armored",
    },
    "thor": {
        "id": "thor",
        "name": "THOR",
        "universe": "MCU / HQ · Deus do Trovão",
        "types": ["ELÉTRICO", "VOADOR"],
        "level": 99,
        "primary": "#2d3548",
        "secondary": "#1c2230",
        "trim": "#cfd9e8",
        "skin": "#f2bfa0",
        "eyes": "#80f5ff",
        "glow": "#4deaff",
        "headgear": "thor_winged_helm",
        "eyes_style": "glowing_god",
        "mouth_style": "beard_blonde",
        "chest_emblem": "asgard_discs",
        "cape": "#c41e2e",
        "back_prop": None,
        "left_prop": None,
        "right_prop": "mjolnir",
        "aura": "thunder_bolts",
        "shoulders": "cape_clasp",
        "hair": "#f0c84b",
    },
    "spider_man": {
        "id": "spider_man",
        "name": "HOMEM-ARANHA",
        "universe": "HQ / MCU · Amigão da Vizinhança",
        "types": ["INSETO", "LUTADOR"],
        "level": 94,
        "primary": "#d9212e",
        "secondary": "#1b459c",
        "trim": "#141820",
        "skin": "#d9212e",
        "eyes": "#ffffff",
        "glow": "#82d4ff",
        "headgear": "spidey_webs",
        "eyes_style": "spidey_lenses",
        "mouth_style": "masked_chin",
        "chest_emblem": "spider_logo",
        "cape": None,
        "back_prop": None,
        "left_prop": "web_line",
        "right_prop": None,
        "aura": "spidey_sense",
        "shoulders": "sleek",
    },
    "wolverine": {
        "id": "wolverine",
        "name": "WOLVERINE",
        "universe": "HQ · X-Men '97 Clássico",
        "types": ["AÇO", "LUTADOR"],
        "level": 97,
        "primary": "#f2c229",
        "secondary": "#1c52a6",
        "trim": "#16181f",
        "skin": "#ebb494",
        "eyes": "#ffffff",
        "glow": "#d8ebff",
        "headgear": "wolverine_cowl",
        "eyes_style": "cowl_white",
        "mouth_style": "stubble_grit",
        "chest_emblem": "tiger_stripes",
        "cape": None,
        "back_prop": None,
        "left_prop": "adamantium_claws",
        "right_prop": "adamantium_claws",
        "aura": "slash_sparks",
        "shoulders": "blue_pauldrons",
    },
    "deadpool": {
        "id": "deadpool",
        "name": "DEADPOOL",
        "universe": "MCU / HQ · Mercenário Tagarela",
        "types": ["LUTADOR", "SOMBRIO"],
        "level": 95,
        "primary": "#cc1f2f",
        "secondary": "#1d2028",
        "trim": "#8c5428",
        "skin": "#cc1f2f",
        "eyes": "#ffffff",
        "glow": "#ff6174",
        "headgear": "deadpool_hood",
        "eyes_style": "deadpool_patches",
        "mouth_style": "masked_chin",
        "chest_emblem": "tac_harness",
        "cape": None,
        "back_prop": "katanas_x",
        "left_prop": None,
        "right_prop": "katana_hand",
        "aura": "crimson_sparks",
        "shoulders": "sleek",
    },
    "doctor_doom": {
        "id": "doctor_doom",
        "name": "DOUTOR DESTINO",
        "universe": "HQ / MCU · Soberano da Latvéria",
        "types": ["AÇO", "PSÍQUICO"],
        "level": 99,
        "primary": "#1d6638",
        "secondary": "#9eaab8",
        "trim": "#e6bf47",
        "skin": "#adb8c7",
        "eyes": "#6bff8f",
        "glow": "#3dff74",
        "headgear": "doom_hood",
        "eyes_style": "angry_visor",
        "mouth_style": "doom_grille",
        "chest_emblem": "gold_clasps",
        "cape": "#17522c",
        "back_prop": None,
        "left_prop": "green_magic",
        "right_prop": "green_magic",
        "aura": "emerald_arcane",
        "shoulders": "cape_clasp",
    },
    "scarlet_witch": {
        "id": "scarlet_witch",
        "name": "FEITICEIRA ESCARLATE",
        "universe": "MCU / HQ · Magia do Caos",
        "types": ["PSÍQUICO", "FADA"],
        "level": 99,
        "primary": "#b81835",
        "secondary": "#5e0d1e",
        "trim": "#ff4769",
        "skin": "#f5c7ad",
        "eyes": "#ff335c",
        "glow": "#ff1f4f",
        "headgear": "wanda_crown",
        "eyes_style": "glowing_god",
        "mouth_style": "human_noble",
        "chest_emblem": "crimson_corset",
        "cape": "#8f1128",
        "back_prop": None,
        "left_prop": "chaos_orb",
        "right_prop": "chaos_orb",
        "aura": "chaos_hex",
        "shoulders": "sleek",
        "hair": "#9e3722",
    },
    "loki": {
        "id": "loki",
        "name": "LOKI",
        "universe": "MCU / HQ · Deus das Histórias",
        "types": ["SOMBRIO", "PSÍQUICO"],
        "level": 97,
        "primary": "#195e3a",
        "secondary": "#141a18",
        "trim": "#e8c043",
        "skin": "#f0c6ab",
        "eyes": "#5eff8e",
        "glow": "#44ff7c",
        "headgear": "loki_horns",
        "eyes_style": "noble_eyes",
        "mouth_style": "smirk",
        "chest_emblem": "gold_armor",
        "cape": "#144d2f",
        "back_prop": None,
        "left_prop": "green_magic",
        "right_prop": "loki_scepter",
        "aura": "emerald_arcane",
        "shoulders": "armored",
        "hair": "#14161c",
    },
    "thanos": {
        "id": "thanos",
        "name": "THANOS",
        "universe": "MCU / HQ · Guerra Infinita",
        "types": ["SOMBRIO", "PEDRA"],
        "level": 100,
        "primary": "#263b7a",
        "secondary": "#d9af36",
        "trim": "#f5cf5b",
        "skin": "#8f4ca8",
        "eyes": "#ff8cff",
        "glow": "#ffd94a",
        "headgear": "thanos_helm",
        "eyes_style": "angry_visor",
        "mouth_style": "thanos_chin",
        "chest_emblem": "titan_armor",
        "cape": None,
        "back_prop": None,
        "left_prop": "infinity_gauntlet",
        "right_prop": None,
        "aura": "infinity_gems",
        "shoulders": "gold_pauldrons",
    },
}


# ── Custom Character Persistence & Smart Marvel Preset / AI Synthesis ────────

_MARVEL_PRESETS_DB: dict[str, dict[str, Any]] = {
    "venom": {
        "name": "VENOM",
        "universe": "HQ / MCU · Protetor Letal",
        "types": ["SOMBRIO", "VENENOSO"],
        "primary": "#1d2230",
        "secondary": "#10131c",
        "trim": "#f0f4fa",
        "skin": "#1d2230",
        "eyes": "#ffffff",
        "glow": "#a4c8ff",
        "headgear": "smooth_symbiote",
        "eyes_style": "venom_eyes",
        "mouth_style": "venom_fangs",
        "chest_emblem": "white_spider",
        "cape": None,
        "left_prop": "claws_tech",
        "right_prop": "claws_tech",
        "aura": "violet_data",
        "shoulders": "armored",
    },
    "pantera": {
        "name": "PANTERA NEGRA",
        "universe": "MCU / HQ · Rei de Wakanda",
        "types": ["LUTADOR", "AÇO"],
        "primary": "#1f212b",
        "secondary": "#12131a",
        "trim": "#d2d8e6",
        "skin": "#1f212b",
        "eyes": "#ffffff",
        "glow": "#9e4dff",
        "headgear": "panther_ears",
        "eyes_style": "cowl_white",
        "mouth_style": "masked_chin",
        "chest_emblem": "panther_necklace",
        "cape": None,
        "left_prop": "claws_tech",
        "right_prop": "claws_tech",
        "aura": "violet_data",
        "shoulders": "sleek",
    },
    "motoqueiro": {
        "name": "MOTOQUEIRO FANTASMA",
        "universe": "HQ / MCU · Espírito de Vingança",
        "types": ["FOGO", "FANTASMA"],
        "primary": "#1d2028",
        "secondary": "#101218",
        "trim": "#c4cddb",
        "skin": "#f2ead8",
        "eyes": "#ff7300",
        "glow": "#ff8800",
        "headgear": "hellfire_crown",
        "eyes_style": "glowing_god",
        "mouth_style": "skull_jaw",
        "chest_emblem": "spikes_jacket",
        "cape": None,
        "left_prop": "hell_chain",
        "right_prop": "fire_orb",
        "aura": "hellfire",
        "shoulders": "armored",
    },
    "magneto": {
        "name": "MAGNETO",
        "universe": "HQ · Mestre do Magnetismo",
        "types": ["AÇO", "PSÍQUICO"],
        "primary": "#b81d33",
        "secondary": "#6b2687",
        "trim": "#9c33ba",
        "skin": "#f0bfa3",
        "eyes": "#e2b8ff",
        "glow": "#c466ff",
        "headgear": "magneto_helm",
        "eyes_style": "glowing_god",
        "mouth_style": "human_calm",
        "chest_emblem": "gold_clasps",
        "cape": "#6b2687",
        "left_prop": "energy_orb",
        "right_prop": "energy_orb",
        "aura": "violet_data",
        "shoulders": "cape_clasp",
        "hair": "#e8edf5",
    },
    "hulk": {
        "name": "HULK",
        "universe": "MCU / HQ · O Incrível Hulk",
        "types": ["LUTADOR", "TERRA"],
        "primary": "#3c9e36",
        "secondary": "#5c3385",
        "trim": "#2b7526",
        "skin": "#46b03f",
        "eyes": "#7dff59",
        "glow": "#62ff42",
        "headgear": "messy_hair",
        "eyes_style": "angry_visor",
        "mouth_style": "roar_teeth",
        "chest_emblem": "muscle_pectorals",
        "cape": None,
        "left_prop": None,
        "right_prop": None,
        "aura": "emerald_arcane",
        "shoulders": "armored",
        "hair": "#172418",
    },
    "ciclope": {
        "name": "CICLOPE",
        "universe": "HQ · Líder dos X-Men",
        "types": ["PSÍQUICO", "LUTADOR"],
        "primary": "#1c4ea6",
        "secondary": "#f2c229",
        "trim": "#f2c229",
        "skin": "#f0bfa3",
        "eyes": "#ff2233",
        "glow": "#ff1e38",
        "headgear": "messy_hair",
        "eyes_style": "ruby_visor",
        "mouth_style": "human_calm",
        "chest_emblem": "tac_harness",
        "cape": None,
        "left_prop": None,
        "right_prop": "ray_blast",
        "aura": "crimson_sparks",
        "shoulders": "sleek",
        "hair": "#6b3c21",
    },
    "demolidor": {
        "name": "DEMOLIDOR",
        "universe": "MCU / HQ · Homem Sem Medo",
        "types": ["LUTADOR", "SOMBRIO"],
        "primary": "#a31826",
        "secondary": "#660e18",
        "trim": "#d62839",
        "skin": "#ebb494",
        "eyes": "#ff3d54",
        "glow": "#ff3d54",
        "headgear": "devil_horns",
        "eyes_style": "visor_slits",
        "mouth_style": "stubble_grit",
        "chest_emblem": "dd_emblem",
        "cape": None,
        "left_prop": "baton",
        "right_prop": "baton",
        "aura": "crimson_sparks",
        "shoulders": "sleek",
    },
}


def load_custom_characters() -> dict[str, dict[str, Any]]:
    if not CUSTOM_AVATARS_FILE.is_file():
        return {}
    try:
        raw = json.loads(CUSTOM_AVATARS_FILE.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except Exception:
        return {}


def save_custom_character(bp: dict[str, Any]) -> None:
    CUSTOM_AVATARS_FILE.parent.mkdir(parents=True, exist_ok=True)
    cur = load_custom_characters()
    cur[bp["id"]] = bp
    CUSTOM_AVATARS_FILE.write_text(
        json.dumps(cur, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def get_all_characters() -> dict[str, dict[str, Any]]:
    merged = dict(BUILTIN_CHARACTERS)
    merged.update(load_custom_characters())
    return merged


def resolve_character_id(query: str) -> Optional[str]:
    """Fuzzy-match a spoken or typed Marvel character name in PT-BR or EN."""
    q = (query or "").strip().lower()
    if not q:
        return None
    chars = get_all_characters()
    if q in chars:
        return q
    aliases = {
        "ultron": "ultron_mcu",
        "ultron prime": "ultron_mcu",
        "ultron mcu": "ultron_mcu",
        "ultron hq": "ultron_hq",
        "ultron classico": "ultron_hq",
        "ultron clássico": "ultron_hq",
        "friday": "friday_holo",
        "jocasta": "friday_holo",
        "visao": "vision",
        "visão": "vision",
        "vision": "vision",
        "homem de ferro": "iron_man",
        "iron man": "iron_man",
        "tony stark": "iron_man",
        "capitao america": "captain_america",
        "capitão américa": "captain_america",
        "steve rogers": "captain_america",
        "thor": "thor",
        "homem aranha": "spider_man",
        "homem-aranha": "spider_man",
        "spider-man": "spider_man",
        "spiderman": "spider_man",
        "peter parker": "spider_man",
        "wolverine": "wolverine",
        "logan": "wolverine",
        "deadpool": "deadpool",
        "wade wilson": "deadpool",
        "doutor destino": "doctor_doom",
        "dr destino": "doctor_doom",
        "doctor doom": "doctor_doom",
        "doom": "doctor_doom",
        "feiticeira escarlate": "scarlet_witch",
        "wanda": "scarlet_witch",
        "scarlet witch": "scarlet_witch",
        "loki": "loki",
        "thanos": "thanos",
    }
    for k, cid in aliases.items():
        if k == q or k in q:
            if cid in chars:
                return cid
    for cid, bp in chars.items():
        nm = str(bp.get("name") or "").lower()
        if q in cid or q in nm or nm in q:
            return cid
    return None


def generate_custom_marvel_character(character_query: str) -> dict[str, Any]:
    """
    Create a brand-new Pokémon-style Marvel character blueprint from any MCU/HQ name!
    Matches rich presets first, then optionally consults Gemini to pick authentic
    colors, headgear, eyes, cape, weapons, and Pokémon types, with deterministic fallback.
    """
    raw_name = (character_query or "Herói Marvel").strip()
    slug = re.sub(r"[^a-z0-9]+", "_", raw_name.lower()).strip("_") or f"marvel_{int(time.time())}"
    cid = f"custom_{slug}"

    # 1. Check built-in preset archetypes for famous extra Marvel icons
    ql = raw_name.lower()
    for key, preset in _MARVEL_PRESETS_DB.items():
        if key in ql or preset["name"].lower() in ql:
            bp = dict(preset)
            bp["id"] = cid
            bp.setdefault("level", 96)
            bp.setdefault("back_prop", None)
            save_custom_character(bp)
            return bp

    # 2. Ask Gemini (fast structured JSON) to map the Marvel character's iconic HQ/MCU visual traits
    bp: Optional[dict[str, Any]] = None
    try:
        from google import genai
        from memory.config_manager import get_gemini_key
        key = get_gemini_key()
        if key and len(key) > 15:
            client = genai.Client(api_key=key)
            schema_prompt = (
                f"Generate a Pokémon pixel-art sprite blueprint JSON for the Marvel (MCU/Comics) character: '{raw_name}'.\n"
                "Return ONLY valid JSON with these exact keys:\n"
                "{\n"
                '  "name": "UPPERCASE PORTUGUESE NAME",\n'
                '  "universe": "MCU / HQ · Subtitle in Portuguese",\n'
                '  "types": ["TYPE1_PT", "TYPE2_PT"],\n'
                '  "level": 96,\n'
                '  "primary": "#RRGGBB main suit/body color",\n'
                '  "secondary": "#RRGGBB secondary armor/pants color",\n'
                '  "trim": "#RRGGBB belt/emblem/accent color",\n'
                '  "skin": "#RRGGBB face skin or full-mask color",\n'
                '  "eyes": "#RRGGBB eye/visor color",\n'
                '  "glow": "#RRGGBB power aura color",\n'
                '  "hair": "#RRGGBB hair color or empty string",\n'
                '  "headgear": "one of: none, messy_hair, iron_faceplate, cap_helmet, thor_winged_helm, spidey_webs, wolverine_cowl, deadpool_hood, doom_hood, wanda_crown, loki_horns, thanos_helm, panther_ears, magneto_helm, hellfire_crown, devil_horns, smooth_symbiote",\n'
                '  "eyes_style": "one of: hero_eyes, angry_visor, visor_slits, spidey_lenses, cowl_white, deadpool_patches, glowing_god, noble_eyes, venom_eyes, ruby_visor",\n'
                '  "mouth_style": "one of: human_calm, human_noble, masked_chin, iron_jaw_slit, ultron_grille, beard_blonde, stubble_grit, venom_fangs, skull_jaw, roar_teeth, smirk",\n'
                '  "chest_emblem": "one of: arc_reactor, white_star, spider_logo, white_spider, solar_diamond, gold_clasps, tac_harness, panther_necklace, dd_emblem, titan_armor",\n'
                '  "cape": "#RRGGBB cape color or null",\n'
                '  "back_prop": "one of: null, katanas_x, holo_wings",\n'
                '  "left_prop": "one of: null, energy_orb, repulsor, cap_shield, adamantium_claws, green_magic, chaos_orb, infinity_gauntlet, hell_chain, baton, claws_tech, web_line",\n'
                '  "right_prop": "one of: null, mjolnir, repulsor, adamantium_claws, katana_hand, green_magic, chaos_orb, loki_scepter, ray_blast, fire_orb, baton, claws_tech",\n'
                '  "aura": "one of: crimson_sparks, violet_data, solar_gold, arc_blue, thunder_bolts, spidey_sense, slash_sparks, emerald_arcane, chaos_hex, infinity_gems, hellfire",\n'
                '  "shoulders": "one of: armored, sleek, cape_clasp, blue_pauldrons, gold_pauldrons"\n'
                "}"
            )
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=schema_prompt,
            )
            txt = (resp.text or "").strip()
            m = re.search(r"\{.*\}", txt, flags=re.S)
            if m:
                parsed = json.loads(m.group(0))
                if isinstance(parsed, dict) and parsed.get("primary"):
                    bp = parsed
    except Exception as exc:
        print(f"[PixelAvatars] Offline/fallback blueprint synthesis for '{raw_name}': {exc}")

    if not bp:
        # Deterministic hash-based fallback so offline generation always works
        h = sum((i + 1) * ord(c) for i, c in enumerate(raw_name))
        palettes = [
            ("#c91e2c", "#1f3c7a", "#f0c03c", "#5cebff"),
            ("#242938", "#4f2580", "#d4dce8", "#b55cff"),
            ("#195e3a", "#182026", "#e8c043", "#4dff88"),
            ("#1f4e9e", "#8f1d2c", "#eef3fa", "#75f4ff"),
        ]
        p1, p2, tr, gl = palettes[h % len(palettes)]
        bp = {
            "name": raw_name.upper()[:22],
            "universe": "Marvel · Avatar Customizado",
            "types": ["HERÓI", "ENERGIA"],
            "level": 95,
            "primary": p1,
            "secondary": p2,
            "trim": tr,
            "skin": "#ebb494",
            "eyes": "#ffffff",
            "glow": gl,
            "headgear": "cap_helmet",
            "eyes_style": "cowl_white",
            "mouth_style": "human_calm",
            "chest_emblem": "solar_diamond",
            "cape": p1 if (h % 2 == 0) else None,
            "back_prop": None,
            "left_prop": "energy_orb",
            "right_prop": None,
            "aura": "arc_blue",
            "shoulders": "armored",
        }

    bp["id"] = cid
    bp["name"] = str(bp.get("name") or raw_name.upper())[:22]
    bp.setdefault("universe", "Marvel · MCU & HQ")
    bp.setdefault("types", ["HERÓI"])
    bp.setdefault("level", 96)
    save_custom_character(bp)
    return bp


# ── Low-Level Crisp Pixel Buffer (`PixelCanvas`) ─────────────────────────────

class PixelCanvas:
    """RGBA uint8 pixel-art grid with selective Pokémon outlining & GBA quantization."""

    def __init__(self, w: int, h: int):
        self.w = w
        self.h = h
        self.buf = np.zeros((h, w, 4), dtype=np.uint8)

    def px(self, x: int, y: int, rgba: tuple[int, int, int, int]) -> None:
        if 0 <= x < self.w and 0 <= y < self.h and rgba[3] > 0:
            self.buf[y, x] = rgba

    def rect(self, x: int, y: int, w: int, h: int, rgba: tuple[int, int, int, int]) -> None:
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        if x1 > x0 and y1 > y0 and rgba[3] > 0:
            self.buf[y0:y1, x0:x1] = rgba

    def hline(self, x0: int, x1: int, y: int, rgba: tuple[int, int, int, int]) -> None:
        if 0 <= y < self.h:
            xa, xb = max(0, min(x0, x1)), min(self.w - 1, max(x0, x1))
            if xb >= xa:
                self.buf[y, xa : xb + 1] = rgba

    def vline(self, x: int, y0: int, y1: int, rgba: tuple[int, int, int, int]) -> None:
        if 0 <= x < self.w:
            ya, yb = max(0, min(y0, y1)), min(self.h - 1, max(y0, y1))
            if yb >= ya:
                self.buf[ya : yb + 1, x] = rgba

    def circle(self, cx: int, cy: int, r: int, rgba: tuple[int, int, int, int]) -> None:
        r2 = r * r
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx * dx + dy * dy <= r2:
                    self.px(cx + dx, cy + dy, rgba)

    def apply_selective_outline(self, dark_tint: tuple[int, int, int, int] = (14, 16, 26, 255)) -> None:
        """
        Authentic Nintendo DS / GBA Pokémon selective 1px outline ('sel-out'):
        Top-left outer contour gets a dark colored shade of the adjacent pixel;
        bottom-right outer contour gets crisp deep ink black-navy.
        """
        alpha = self.buf[:, :, 3] > 0
        out_buf = self.buf.copy()
        for y in range(1, self.h - 1):
            for x in range(1, self.w - 1):
                if alpha[y, x]:
                    continue
                # Check 4-connected neighbors
                n_up = alpha[y - 1, x]
                n_dn = alpha[y + 1, x]
                n_lf = alpha[y, x - 1]
                n_rt = alpha[y, x + 1]
                if not (n_up or n_dn or n_lf or n_rt):
                    continue
                # Top or left border -> tinted dark outline from adjacent pixel
                if n_dn or n_rt:
                    ref = self.buf[y + 1, x] if n_dn else self.buf[y, x + 1]
                    out_buf[y, x] = (
                        max(10, int(ref[0] * 0.28)),
                        max(10, int(ref[1] * 0.28)),
                        max(16, int(ref[2] * 0.32)),
                        255,
                    )
                else:
                    # Bottom or right shadow contour -> deep ink outline
                    out_buf[y, x] = dark_tint
        self.buf = out_buf

    def apply_gba_gen3_filter(self) -> None:
        """
        Authentic GBA FireRed/Emerald 15-bit RGB555 color quantization + subtle
        2x2 Bayer ordered dithering on midtones.
        """
        bayer = np.array([[0, 8], [12, 4]], dtype=np.int16) - 6
        tile = np.tile(bayer, (self.h // 2 + 1, self.w // 2 + 1))[: self.h, : self.w]
        mask = self.buf[:, :, 3] > 0
        rgb = self.buf[:, :, :3].astype(np.int16)
        for ch in range(3):
            c = np.clip(rgb[:, :, ch] + tile, 0, 255)
            # Quantize to 5-bit GBA color depth (steps of 8)
            c = (c // 16) * 16 + 4
            rgb[:, :, ch] = np.clip(c, 0, 255)
        self.buf[mask, :3] = rgb[mask].astype(np.uint8)

    def to_qimage(self) -> QImage:
        arr = np.ascontiguousarray(self.buf)
        qimg = QImage(arr.data, self.w, self.h, self.w * 4, QImage.Format.Format_RGBA8888)
        return qimg.copy()


# ── Full-Body Pokémon Battle Sprite Renderer (64x64 Grid) ────────────────────

def render_battle_sprite(
    bp: dict[str, Any],
    phase: float = 0.0,
    mouth_open: float = 0.0,
    blink: bool = False,
    speaking: bool = False,
    thinking: bool = False,
    sleeping: bool = False,
    gba_mode: bool = False,
) -> QImage:
    """
    Render a crisp 64x64 Pokémon-proportioned Marvel battle sprite!
    Uses classic Pokémon chibi/heroic proportions (large expressive 20x18 head,
    chunky shaded torso, heroic stance, dynamic cape/weapons & pixel FX).
    """
    c = PixelCanvas(64, 64)

    pri = _hex_rgba(bp.get("primary", "#888888"))
    pri_hi = _shade(pri, 1.38)
    pri_sh = _shade(pri, 0.64)

    sec = _hex_rgba(bp.get("secondary", "#444455"))
    sec_hi = _shade(sec, 1.32)
    sec_sh = _shade(sec, 0.62)

    trim = _hex_rgba(bp.get("trim", "#f0c03c"))
    trim_hi = _shade(trim, 1.40)
    trim_sh = _shade(trim, 0.65)

    skin = _hex_rgba(bp.get("skin", "#ebb494"))
    skin_hi = _shade(skin, 1.22)
    skin_sh = _shade(skin, 0.74)

    eyes = _hex_rgba(bp.get("eyes", "#ffffff"))
    glow = _hex_rgba(bp.get("glow", "#5cebff"))
    glow_hi = _shade(glow, 1.55)
    dark = (22, 24, 34, 255)

    # GBA uses stepped 6-FPS frame quantization; Gen-5 uses smooth sub-part motion
    anim_t = (math.floor(phase * 6.0) / 6.0) if gba_mode else phase
    bob = 0 if sleeping else int(round(math.sin(anim_t * 3.4) * 1.0))
    arm_bob = 0 if sleeping else int(round(math.sin(anim_t * 3.4 + 1.1) * 1.0))
    cape_wave = int(round(math.sin(anim_t * 4.2) * 2.0))
    if speaking:
        arm_bob = int(round(math.sin(anim_t * 9.0) * 1.4))

    cx = 32
    by = 1 + bob  # vertical body offset

    # ── 1. Back Layer: Cape / Katanas / Holo Wings ───────────────────────────
    cape_hex = bp.get("cape")
    if cape_hex:
        cp = _hex_rgba(cape_hex)
        cp_sh = _shade(cp, 0.62)
        cp_hi = _shade(cp, 1.25)
        for dy in range(24, 55):
            spread = 9 + (dy - 24) // 3
            sway = int(round(cape_wave * ((dy - 24) / 30.0)))
            c.hline(cx - spread + sway, cx + spread + sway, dy + by // 2, cp)
            c.hline(cx - spread + sway, cx - spread + 3 + sway, dy + by // 2, cp_hi)
            c.hline(cx + spread - 3 + sway, cx + spread + sway, dy + by // 2, cp_sh)

    back_prop = bp.get("back_prop")
    if back_prop == "katanas_x":
        steel = (210, 222, 238, 255)
        hilt = (35, 38, 48, 255)
        for i in range(14):
            c.px(cx - 13 + i, 13 + i + by, steel if i > 3 else hilt)
            c.px(cx - 12 + i, 13 + i + by, steel if i > 3 else trim)
            c.px(cx + 13 - i, 13 + i + by, steel if i > 3 else hilt)
            c.px(cx + 12 - i, 13 + i + by, steel if i > 3 else trim)
    elif back_prop == "holo_wings":
        w_col = _shade(glow, 1.1)
        w_dim = _shade(glow, 0.65)
        flap = int(round(math.sin(anim_t * 5.0) * 1.0))
        for row, span in enumerate((15, 18, 17, 14, 11, 8)):
            yy = 25 + row * 3 + by + flap
            c.hline(cx - span, cx - 9, yy, w_col)
            c.hline(cx + 9, cx + span, yy, w_col)
            c.hline(cx - span + 2, cx - 10, yy + 1, w_dim)
            c.hline(cx + 10, cx + span - 2, yy + 1, w_dim)

    # ── 2. Legs & Heroic Boots (Static Grounded Anchor at y=47..58) ──────────
    # Left leg (x: 23..29), Right leg (x: 35..41)
    c.rect(24, 45 + by, 6, 7, sec)
    c.rect(24, 45 + by, 2, 7, sec_hi)
    c.rect(28, 45 + by, 2, 7, sec_sh)

    c.rect(34, 45 + by, 6, 7, sec)
    c.rect(34, 45 + by, 2, 7, sec_hi)
    c.rect(38, 45 + by, 2, 7, sec_sh)

    # Boots (grounded at y=52..58 so feet stay planted!)
    boot_col = pri if bp.get("id") in ("spider_man", "iron_man", "captain_america", "wolverine", "super") else sec_sh
    if bp.get("id") == "wolverine":
        boot_col = sec
    elif bp.get("id") == "captain_america":
        boot_col = _hex_rgba("#c41e2a")
    boot_hi = _shade(boot_col, 1.3)
    boot_sh = _shade(boot_col, 0.62)
    c.rect(22, 52, 8, 6, boot_col)
    c.rect(22, 52, 3, 5, boot_hi)
    c.rect(21, 56, 9, 2, boot_sh)

    c.rect(34, 52, 8, 6, boot_col)
    c.rect(34, 52, 3, 5, boot_hi)
    c.rect(34, 56, 9, 2, boot_sh)

    # ── 3. Torso, Belt & Chest Emblem (y=29..45) ─────────────────────────────
    is_bulk = bp.get("id") in ("thanos", "hulk", "custom_hulk", "thor", "ultron_mcu")
    tw = 18 if is_bulk else 16
    tx = cx - tw // 2
    c.rect(tx, 30 + by, tw, 13, pri)
    c.rect(tx, 30 + by, 4, 12, pri_hi)
    c.rect(tx + tw - 4, 30 + by, 4, 13, pri_sh)

    # Belt / Waist
    c.rect(tx + 1, 42 + by, tw - 2, 3, trim)
    c.rect(cx - 2, 42 + by, 4, 3, trim_hi)

    # Shoulders
    sh_style = bp.get("shoulders", "armored")
    if sh_style in ("armored", "blue_pauldrons", "gold_pauldrons"):
        p_col = sec if sh_style == "blue_pauldrons" else (trim if sh_style == "gold_pauldrons" else pri_hi)
        p_sh = _shade(p_col, 0.65)
        c.rect(tx - 4, 29 + by, 5, 5, p_col)
        c.hline(tx - 4, tx, 33 + by, p_sh)
        c.rect(tx + tw - 1, 29 + by, 5, 5, p_col)
        c.hline(tx + tw - 1, tx + tw + 3, 33 + by, p_sh)
    elif sh_style == "cape_clasp":
        c.rect(tx + 1, 30 + by, 3, 3, trim_hi)
        c.rect(tx + tw - 4, 30 + by, 3, 3, trim_hi)

    # Chest Emblems
    emblem = bp.get("chest_emblem")
    pulse_col = glow_hi if (speaking or int(anim_t * 4) % 2 == 0) else glow
    if emblem == "arc_reactor":
        c.rect(cx - 3, 33 + by, 6, 5, trim)
        c.rect(cx - 2, 34 + by, 4, 3, glow_hi)
        c.px(cx, 35 + by, (255, 255, 255, 255))
    elif emblem in ("ultron_core", "rib_reactor"):
        c.hline(cx - 5, cx + 5, 33 + by, pulse_col)
        c.hline(cx - 4, cx + 4, 36 + by, pulse_col)
        c.rect(cx - 2, 33 + by, 4, 5, glow_hi)
    elif emblem == "white_star":
        star = (245, 250, 255, 255)
        c.vline(cx, 32 + by, 38 + by, star)
        c.hline(cx - 3, cx + 3, 34 + by, star)
        c.px(cx - 2, 37 + by, star); c.px(cx + 2, 37 + by, star)
        # Red/white abdominal stripes
        for sx in (-4, 0, 4):
            c.vline(cx + sx, 39 + by, 41 + by, (240, 245, 255, 255))
            c.vline(cx + sx + 2, 39 + by, 41 + by, (210, 35, 45, 255))
    elif emblem in ("spider_logo", "white_spider"):
        sp_c = (245, 248, 255, 255) if emblem == "white_spider" else dark
        c.rect(cx - 1, 33 + by, 3, 5, sp_c)
        for dy_s in (-2, 0, 2):
            c.px(cx - 3, 35 + dy_s + by, sp_c)
            c.px(cx - 2, 35 + dy_s + by, sp_c)
            c.px(cx + 2, 35 + dy_s + by, sp_c)
            c.px(cx + 3, 35 + dy_s + by, sp_c)
    elif emblem in ("solar_diamond", "diamond_core"):
        c.vline(cx, 32 + by, 38 + by, pulse_col)
        c.hline(cx - 2, cx + 2, 35 + by, glow_hi)
    elif emblem == "asgard_discs":
        for dx_d, dy_d in ((-4, 33), (3, 33), (-4, 38), (3, 38)):
            c.rect(cx + dx_d, dy_d + by, 3, 3, trim_hi)
    elif emblem == "tiger_stripes":
        for dy_t in (32, 36, 39):
            c.hline(tx, tx + 3, dy_t + by, dark)
            c.hline(tx + tw - 4, tx + tw - 1, dy_t + by, dark)
        c.rect(cx - 2, 42 + by, 4, 3, (215, 35, 45, 255))
    elif emblem == "tac_harness":
        c.vline(cx - 4, 30 + by, 42 + by, dark)
        c.vline(cx + 4, 30 + by, 42 + by, dark)
        c.rect(cx - 2, 42 + by, 4, 3, (220, 35, 45, 255))
    elif emblem == "panther_necklace":
        for dx_n in (-5, -3, -1, 1, 3, 5):
            c.vline(cx + dx_n, 31 + by, 33 + by, trim_hi)
    elif emblem == "crimson_corset":
        c.rect(tx + 2, 31 + by, tw - 4, 11, sec)
        c.vline(cx, 31 + by, 41 + by, trim)
    elif emblem in ("titan_armor", "gold_armor"):
        c.hline(tx, tx + tw - 1, 31 + by, trim)
        c.vline(cx - 4, 31 + by, 42 + by, trim)
        c.vline(cx + 4, 31 + by, 42 + by, trim)

    # ── 4. Arms & Signature Marvel Props / Weapons ───────────────────────────
    ay = 31 + by + arm_bob
    lx = tx - 5
    rx = tx + tw + 1
    c.rect(lx, ay, 4, 10, pri)
    c.rect(lx, ay + 7, 4, 4, sec if bp.get("id") == "wolverine" else pri_sh)
    c.rect(rx, ay, 4, 10, pri)
    c.rect(rx, ay + 7, 4, 4, sec if bp.get("id") == "wolverine" else pri_sh)

    # Left Hand Prop
    lprop = bp.get("left_prop")
    if lprop == "cap_shield":
        # Iconic circular Vibranium Shield with crisp dark pixel rim!
        sx, sy = lx - 2, ay + 5
        c.circle(sx, sy, 8, dark)
        c.circle(sx, sy, 7, (214, 32, 44, 255))
        c.circle(sx, sy, 5, (240, 246, 255, 255))
        c.circle(sx, sy, 3, (214, 32, 44, 255))
        c.circle(sx, sy, 2, (32, 86, 186, 255))
        c.px(sx, sy, (255, 255, 255, 255))
    elif lprop == "infinity_gauntlet":
        c.rect(lx - 3, ay + 4, 8, 9, dark)
        c.rect(lx - 2, ay + 5, 6, 7, (235, 188, 48, 255))
        c.rect(lx - 2, ay + 5, 2, 7, (255, 226, 102, 255))
        gems = [(255, 140, 0, 255), (255, 35, 55, 255), (50, 140, 255, 255),
                (180, 60, 255, 255), (50, 240, 100, 255), (255, 240, 60, 255)]
        for gi, gc in enumerate(gems):
            c.px(lx - 1 + (gi % 3) * 2, ay + 7 + (gi // 3) * 2, gc)
    elif lprop == "adamantium_claws":
        silver = (226, 236, 250, 255)
        for cx_off in (-1, 1, 3):
            c.vline(lx + cx_off, ay + 11, ay + 16, silver)
    elif lprop == "claws_tech":
        for cx_off in (0, 2):
            c.vline(lx + cx_off, ay + 11, ay + 14, glow_hi)
    elif lprop in ("energy_orb", "repulsor", "green_magic", "chaos_orb"):
        orb_c = (70, 255, 130, 255) if lprop == "green_magic" else (
            (255, 35, 85, 255) if lprop == "chaos_orb" else pulse_col
        )
        c.circle(lx + 1, ay + 11, 3 if speaking else 2, orb_c)
        c.px(lx + 1, ay + 11, (255, 255, 255, 255))
    elif lprop == "web_line":
        for wi in range(10):
            c.px(lx - wi // 2, ay + 10 - wi, (238, 244, 252, 255))
    elif lprop == "hell_chain":
        for ci in range(8):
            c.px(lx - (ci % 2), ay + 10 + ci, (200, 210, 224, 255))

    # Right Hand Prop
    rprop = bp.get("right_prop")
    if rprop == "mjolnir":
        # Mjolnir Hammer raised with crisp pixel outline!
        hx_m, hy_m = rx + 4, ay - 5
        c.vline(hx_m, hy_m + 5, hy_m + 14, (125, 78, 45, 255))
        c.rect(hx_m - 5, hy_m - 1, 11, 8, dark)
        c.rect(hx_m - 4, hy_m, 9, 6, (186, 200, 218, 255))
        c.rect(hx_m - 4, hy_m, 9, 2, (232, 242, 255, 255))
        if speaking or int(anim_t * 5) % 2 == 0:
            c.px(hx_m - 6, hy_m - 2, glow_hi)
            c.px(hx_m + 6, hy_m - 1, glow_hi)
    elif rprop == "adamantium_claws":
        silver = (226, 236, 250, 255)
        for cx_off in (0, 2, 4):
            c.vline(rx + cx_off, ay + 11, ay + 16, silver)
    elif rprop == "katana_hand":
        c.rect(rx + 1, ay + 7, 3, 3, dark)
        for ki in range(13):
            c.px(rx + 3 + ki // 2, ay + 5 - ki, (226, 236, 248, 255))
    elif rprop == "loki_scepter":
        c.vline(rx + 3, ay - 6, ay + 15, (235, 192, 62, 255))
        c.rect(rx + 2, ay - 9, 3, 4, (235, 192, 62, 255))
        c.px(rx + 3, ay - 8, (80, 220, 255, 255))
    elif rprop in ("repulsor", "green_magic", "chaos_orb", "ray_blast", "fire_orb"):
        orb_c = (70, 255, 130, 255) if rprop == "green_magic" else (
            (255, 35, 85, 255) if rprop == "chaos_orb" else (
                (255, 130, 20, 255) if rprop == "fire_orb" else pulse_col
            )
        )
        c.circle(rx + 2, ay + 11, 3 if speaking else 2, orb_c)
        c.px(rx + 2, ay + 11, (255, 255, 255, 255))
    elif rprop == "claws_tech":
        for cx_off in (1, 3):
            c.vline(rx + cx_off, ay + 11, ay + 14, glow_hi)

    # ── 5. Head, Helmet, Mask, Eyes & Lip-Synced Mouth (y=9..29) ─────────────
    hx, hy, hw, hh = cx - 9, 11 + by, 18, 18

    # Optional long flowing hair behind/around head (Thor, Wanda, Loki, Friday)
    hair_hex = bp.get("hair")
    if hair_hex and bp.get("headgear") in ("thor_winged_helm", "wanda_crown", "loki_horns", "sleek_tiara_ai"):
        hr = _hex_rgba(hair_hex)
        hr_sh = _shade(hr, 0.68)
        c.rect(hx - 2, hy + 5, 3, 15, hr)
        c.rect(hx + hw - 1, hy + 5, 3, 15, hr_sh)

    # Base head shape (3-tier rounded dome + tapered chin + 1px dark chin/neck separator)
    head_base = skin
    headgear = bp.get("headgear", "")
    if headgear in ("iron_faceplate", "cap_helmet", "doom_hood", "ultron_crest", "thanos_helm", "magneto_helm"):
        c.rect(hx + 4, hy, hw - 8, 1, pri_hi)
        c.rect(hx + 2, hy + 1, hw - 4, 2, pri_hi)
        c.rect(hx + 1, hy + 3, hw - 2, 6, pri)
        c.rect(hx, hy + 5, hw, 5, pri)
        c.rect(hx, hy + 10, hw, 4, skin)
        c.rect(hx + 1, hy + 14, hw - 2, 2, skin)
        c.rect(hx + 3, hy + 16, hw - 6, 2, skin_sh)
    else:
        c.rect(hx + 4, hy, hw - 8, 1, _shade(head_base, 1.24))
        c.rect(hx + 2, hy + 1, hw - 4, 2, _shade(head_base, 1.18))
        c.rect(hx + 1, hy + 3, hw - 2, hh - 5, head_base)
        c.rect(hx, hy + 5, hw, hh - 9, head_base)
        c.rect(hx + 1, hy + 14, hw - 2, 2, head_base)
        c.rect(hx + 3, hy + 16, hw - 6, 2, skin_sh)

    # Crisp 1px Pokémon dark chin-to-chest depth contour!
    c.hline(hx + 3, hx + hw - 4, hy + 18, dark)
    c.px(hx + 1, hy + 16, dark); c.px(hx + 2, hy + 17, dark)
    c.px(hx + hw - 2, hy + 16, dark); c.px(hx + hw - 3, hy + 17, dark)

    # Head-left highlight & head-right shadow
    c.vline(hx + 1, hy + 5, hy + 13, _shade(head_base, 1.18))
    c.vline(hx + hw - 2, hy + 5, hy + 13, _shade(head_base, 0.76))

    # Distinctive Character Headgear Details
    if headgear == "wolverine_cowl":
        # Iconic swept-back black Wolverine mask fins + V-brow + yellow bridge!
        c.rect(hx + 2, hy + 1, hw - 4, 9, pri)
        for fi in range(8):
            c.vline(hx - fi // 2, hy + 4 - fi, hy + 11 - fi // 2, dark)
            c.vline(hx + 1 - fi // 2, hy + 5 - fi, hy + 11 - fi // 2, dark)
            c.vline(hx + hw - 1 + fi // 2, hy + 4 - fi, hy + 11 - fi // 2, dark)
            c.vline(hx + hw - 2 + fi // 2, hy + 5 - fi, hy + 11 - fi // 2, dark)
        c.hline(hx + 1, cx - 3, hy + 9, dark)
        c.hline(cx + 3, hx + hw - 2, hy + 9, dark)
    elif headgear == "loki_horns":
        # Tall curved golden horns + golden brow circlet!
        gold = _hex_rgba("#f0c43e")
        gold_hi = _shade(gold, 1.35)
        c.hline(hx + 1, hx + hw - 2, hy + 6, gold)
        c.rect(cx - 2, hy + 4, 4, 3, gold_hi)
        for hi in range(10):
            curve = (hi * hi) // 16
            c.px(hx + 3 - curve, hy + 3 - hi, gold)
            c.px(hx + 4 - curve, hy + 3 - hi, gold_hi)
            c.px(hx + hw - 4 + curve, hy + 3 - hi, gold)
            c.px(hx + hw - 5 + curve, hy + 3 - hi, gold_hi)
    elif headgear == "wanda_crown":
        cr = _hex_rgba("#e61c42")
        c.hline(hx + 3, hx + hw - 4, hy + 5, cr)
        c.vline(hx + 4, hy, hy + 6, cr)
        c.vline(hx + hw - 5, hy, hy + 6, cr)
        c.vline(cx - 1, hy - 2, hy + 5, cr)
        c.vline(cx + 1, hy - 2, hy + 5, cr)
        c.px(cx, hy + 3, cr)
    elif headgear == "thor_winged_helm":
        silver = (218, 228, 242, 255)
        white = (248, 252, 255, 255)
        c.rect(hx + 1, hy + 1, hw - 2, 6, silver)
        for wi in range(5):
            c.vline(hx - 1 - wi // 2, hy + 1 - wi, hy + 5 - wi // 2, white)
            c.vline(hx + hw + wi // 2, hy + 1 - wi, hy + 5 - wi // 2, white)
    elif headgear == "cap_helmet":
        # White 'A' on forehead + tiny white side wings
        wh = (248, 252, 255, 255)
        c.vline(cx - 1, hy + 2, hy + 6, wh)
        c.vline(cx + 1, hy + 2, hy + 6, wh)
        c.px(cx, hy + 2, wh); c.px(cx, hy + 4, wh)
        c.hline(hx - 2, hx - 1, hy + 5, wh)
        c.hline(hx + hw, hx + hw + 1, hy + 5, wh)
    elif headgear == "iron_faceplate":
        # Red helmet dome + gold faceplate cutout
        c.rect(hx + 3, hy + 5, hw - 6, 12, skin)
        c.vline(hx + 1, hy + 3, hy + 14, pri)
        c.vline(hx + hw - 2, hy + 3, hy + 14, pri_sh)
        c.hline(cx - 2, cx + 2, hy + 3, pri)
    elif headgear == "doom_hood":
        # Deep Latverian green cowl wrapping a riveted iron mask!
        c.rect(hx - 1, hy - 1, hw + 2, 5, pri)
        c.rect(hx - 2, hy + 3, 3, 15, pri)
        c.rect(hx + hw - 1, hy + 3, 3, 15, pri_sh)
        c.rect(hx + 2, hy + 5, hw - 4, 12, skin)
    elif headgear == "classic_antennae":
        # Classic Kirby Ultron side ear-antennae
        c.rect(hx - 2, hy + 6, 2, 5, trim)
        c.vline(hx - 2, hy + 2, hy + 6, trim_hi)
        c.rect(hx + hw, hy + 6, 2, 5, trim)
        c.vline(hx + hw + 1, hy + 2, hy + 6, trim_hi)
    elif headgear == "ultron_crest":
        c.vline(cx - 3, hy + 1, hy + 6, glow)
        c.vline(cx + 3, hy + 1, hy + 6, glow)
        c.rect(hx - 1, hy + 7, 2, 5, pri_hi)
        c.rect(hx + hw - 1, hy + 7, 2, 5, pri_sh)
    elif headgear == "mind_stone":
        c.hline(hx + 2, hx + hw - 3, hy + 2, pri)
        c.rect(cx - 1, hy + 4, 3, 3, (255, 238, 75, 255))
        c.px(cx, hy + 5, (255, 255, 255, 255))
    elif headgear == "sleek_tiara_ai":
        c.hline(hx + 2, hx + hw - 3, hy + 4, trim_hi)
        c.rect(cx - 1, hy + 3, 3, 3, glow_hi)
    elif headgear == "spidey_webs":
        web_c = _shade(pri, 0.55)
        c.vline(cx, hy + 1, hy + 16, web_c)
        c.hline(hx + 2, hx + hw - 3, hy + 5, web_c)
    elif headgear == "panther_ears":
        c.rect(hx + 2, hy - 2, 3, 3, pri_hi)
        c.rect(hx + hw - 5, hy - 2, 3, 3, pri_hi)
    elif headgear == "devil_horns":
        c.vline(hx + 5, hy - 2, hy + 1, trim_hi)
        c.vline(hx + hw - 6, hy - 2, hy + 1, trim_hi)
    elif headgear == "hellfire_crown":
        fl1, fl2 = (255, 110, 15, 255), (255, 225, 65, 255)
        for fx in range(hx + 1, hx + hw - 1, 2):
            fh = 3 + ((fx + int(anim_t * 10)) % 4)
            c.vline(fx, hy - fh, hy + 1, fl1)
            c.vline(fx + 1, hy - fh + 2, hy + 2, fl2)
    elif headgear in ("magneto_helm", "thanos_helm"):
        c.hline(hx + 1, hx + hw - 2, hy + 4, trim)
        c.vline(hx + 3, hy + 4, hy + 15, trim)
        c.vline(hx + hw - 4, hy + 4, hy + 15, trim)
    elif headgear == "messy_hair" and hair_hex:
        hr = _hex_rgba(hair_hex)
        c.rect(hx + 1, hy - 1, hw - 2, 6, hr)
        for sx in range(hx + 2, hx + hw - 2, 3):
            c.px(sx, hy - 2, hr)

    # Eyes / Lenses / Visors (y = hy + 7..11)
    ey = hy + 8
    estyle = bp.get("eyes_style", "hero_eyes")
    if sleeping or blink:
        c.hline(cx - 6, cx - 3, ey + 1, dark)
        c.hline(cx + 3, cx + 6, ey + 1, dark)
    elif estyle == "spidey_lenses":
        # Slanted McFarlane/Romita Spider-Man white lenses with crisp black rim!
        sq = 1 if speaking else 0
        c.rect(cx - 7, ey - 2 + sq, 6, 5 - sq, dark)
        c.px(cx - 8, ey - 3 + sq, dark)
        c.rect(cx - 6, ey - 1 + sq, 4, 3 - sq, (255, 255, 255, 255))
        c.px(cx - 7, ey - 2 + sq, (255, 255, 255, 255))

        c.rect(cx + 2, ey - 2 + sq, 6, 5 - sq, dark)
        c.px(cx + 8, ey - 3 + sq, dark)
        c.rect(cx + 3, ey - 1 + sq, 4, 3 - sq, (255, 255, 255, 255))
        c.px(cx + 7, ey - 2 + sq, (255, 255, 255, 255))
    elif estyle == "deadpool_patches":
        # Black oval mask patches + asymmetrical expressive white eyes!
        c.rect(cx - 7, ey - 2, 5, 6, dark)
        c.rect(cx + 2, ey - 2, 5, 6, dark)
        c.rect(cx - 6, ey, 3, 2, (255, 255, 255, 255))
        # Raised cocky eyebrow eye on right!
        c.rect(cx + 3, ey - 1, 3, 3 if speaking else 2, (255, 255, 255, 255))
    elif estyle == "venom_eyes":
        wh = (250, 252, 255, 255)
        c.rect(cx - 7, ey - 2, 5, 4, wh); c.px(cx - 7, ey - 3, wh)
        c.rect(cx + 2, ey - 2, 5, 4, wh); c.px(cx + 6, ey - 3, wh)
    elif estyle == "ruby_visor":
        c.rect(hx + 2, ey - 1, hw - 4, 3, trim)
        c.hline(hx + 3, hx + hw - 4, ey, glow_hi)
    elif estyle in ("visor_slits", "angry_visor", "classic_ultron"):
        c.hline(cx - 6, cx - 2, ey, eyes)
        c.hline(cx + 2, cx + 6, ey, eyes)
        c.px(cx - 5, ey + 1, glow_hi)
        c.px(cx + 5, ey + 1, glow_hi)
    elif estyle == "cowl_white":
        c.rect(cx - 6, ey - 1, 4, 3, (250, 252, 255, 255))
        c.rect(cx + 2, ey - 1, 4, 3, (250, 252, 255, 255))
    elif estyle == "glowing_god":
        c.rect(cx - 6, ey - 1, 3, 3, glow_hi)
        c.rect(cx + 3, ey - 1, 3, 3, glow_hi)
        c.px(cx - 5, ey, (255, 255, 255, 255))
        c.px(cx + 4, ey, (255, 255, 255, 255))
    else:
        # Classic Pokémon trainer/hero 2x3 eyes with white catchlight
        c.rect(cx - 6, ey - 1, 3, 3, dark)
        c.rect(cx + 3, ey - 1, 3, 3, dark)
        c.px(cx - 6, ey - 1, (255, 255, 255, 255))
        c.px(cx + 3, ey - 1, (255, 255, 255, 255))
        c.px(cx - 5, ey + 1, eyes)
        c.px(cx + 4, ey + 1, eyes)

    # Mouth / Jaw / Beard (Lip-synced to `mouth_open`!)
    my = hy + 13
    mstyle = bp.get("mouth_style", "human_calm")
    m_open_px = 2 if (speaking and mouth_open > 0.38) else (1 if (speaking and mouth_open > 0.14) else 0)

    if mstyle == "classic_ultron_maw":
        # Jack Kirby iconic glowing red open robotic maw with side struts!
        h_maw = 2 + m_open_px
        c.rect(cx - 5, my - 1, 10, h_maw, glow_hi if speaking else eyes)
        c.vline(cx - 3, my - 1, my - 2 + h_maw, trim)
        c.vline(cx + 2, my - 1, my - 2 + h_maw, trim)
    elif mstyle == "ultron_grille":
        col_m = glow_hi if (speaking and m_open_px > 0) else eyes
        c.hline(cx - 4, cx + 4, my, col_m)
        if m_open_px > 0:
            c.hline(cx - 3, cx + 3, my + 1, glow_hi)
    elif mstyle == "doom_grille":
        c.rect(cx - 4, my, 8, 3, dark)
        for gx in range(cx - 3, cx + 4, 2):
            c.vline(gx, my, my + 2, glow_hi if (speaking and m_open_px > 0) else skin_hi)
    elif mstyle == "iron_jaw_slit":
        c.hline(cx - 4, cx + 4, my + 1, glow_hi if (speaking and m_open_px > 0) else dark)
    elif mstyle == "beard_blonde":
        bd = _hex_rgba("#d9ac36")
        c.rect(hx + 2, my, hw - 4, 4, bd)
        if m_open_px > 0:
            c.rect(cx - 2, my + 1, 4, m_open_px, dark)
    elif mstyle == "thanos_chin":
        for gx in range(cx - 4, cx + 5, 2):
            c.vline(gx, my + 2, my + 4, skin_sh)
        c.hline(cx - 3, cx + 3, my, dark)
        if m_open_px > 0:
            c.rect(cx - 2, my, 5, 2, (240, 240, 250, 255))
    elif mstyle == "venom_fangs":
        c.rect(cx - 5, my - 1, 10, 3 + m_open_px, (180, 25, 50, 255))
        for fx in range(cx - 5, cx + 5, 2):
            c.px(fx, my - 1, (250, 252, 255, 255))
            c.px(fx + 1, my + 1 + m_open_px, (250, 252, 255, 255))
    elif mstyle == "masked_chin":
        if m_open_px > 0:
            # Subtle mask jaw flex highlight when talking
            c.hline(cx - 3, cx + 3, my + 1, _shade(head_base, 0.65))
    else:
        if m_open_px > 0:
            c.rect(cx - 2, my, 4, 1 + m_open_px, (150, 35, 50, 255))
        else:
            c.hline(cx - 2, cx + 2, my + 1, dark)

    # ── 6. Selective Pokémon 1px Dark Outline ────────────────────────────────
    c.apply_selective_outline()

    # ── 7. Floating Pokémon Battle FX / Aura Pixels ──────────────────────────
    if sleeping:
        # Classic retro floating 'Z z' pixels
        z_y = 8 - (int(anim_t * 2) % 4)
        z_col = (180, 210, 255, 230)
        c.hline(48, 51, z_y, z_col)
        c.px(50, z_y + 1, z_col); c.px(49, z_y + 2, z_col)
        c.hline(48, 51, z_y + 3, z_col)
    elif speaking or thinking:
        n_sparks = 6 if speaking else 4
        for si in range(n_sparks):
            ang = anim_t * (3.2 if speaking else 1.8) + si * (2.0 * math.pi / n_sparks)
            rad = 22.0 + 3.0 * math.sin(anim_t * 4.0 + si)
            sx = int(round(cx + math.cos(ang) * rad))
            sy = int(round(32 + math.sin(ang) * rad * 0.85))
            c.px(sx, sy, glow_hi)
            c.px(sx + 1, sy, glow)
            c.px(sx, sy + 1, glow)

    if gba_mode:
        c.apply_gba_gen3_filter()

    return c.to_qimage()


# ── Pokémon Mystery Dungeon (PMD) Expressive Portrait Renderer (56x56) ───────

def render_pmd_portrait(
    bp: dict[str, Any],
    phase: float = 0.0,
    mouth_open: float = 0.0,
    blink: bool = False,
    speaking: bool = False,
    thinking: bool = False,
    sleeping: bool = False,
) -> QImage:
    """
    Render an authentic 56x56 Pokémon Mystery Dungeon close-up character portrait!
    Features vibrant diagonal retro gradient background, detailed bust/head zoom,
    expressive lip-synced mouth/visor, and PMD emotion symbols.
    """
    c = PixelCanvas(56, 56)

    pri = _hex_rgba(bp.get("primary", "#888888"))
    sec = _hex_rgba(bp.get("secondary", "#333344"))
    glow = _hex_rgba(bp.get("glow", "#5cebff"))

    # Diagonal PMD striped pixel background
    bg_a = _shade(sec, 0.42)
    bg_b = _shade(pri, 0.34)
    bg_c = _shade(glow, 0.25)
    for y in range(56):
        for x in range(56):
            band = ((x + y + int(phase * 4)) // 6) % 3
            c.buf[y, x] = bg_a if band == 0 else (bg_b if band == 1 else bg_c)

    # Crop & 2x zoom the head+shoulders region (x=18..46, y=5..33 -> 28x28 zoomed 2x to 56x56)
    # from a clean battle sprite render so portrait details match 100%, then enrich!
    base_img = render_battle_sprite(
        bp,
        phase=phase,
        mouth_open=mouth_open,
        blink=blink,
        speaking=speaking,
        thinking=thinking,
        sleeping=sleeping,
        gba_mode=False,
    )
    ptr = base_img.bits()
    ptr.setsize(64 * 64 * 4)
    src = np.frombuffer(ptr, dtype=np.uint8).reshape((64, 64, 4))

    # Extract 28x28 head-and-shoulders crop (x: 18..46, y: 6..34)
    crop = src[6:34, 18:46]
    zoomed = np.repeat(np.repeat(crop, 2, axis=0), 2, axis=1)  # 56x56
    fg_mask = zoomed[:, :, 3] > 0
    c.buf[fg_mask] = zoomed[fg_mask]

    # PMD Emotion Corner Icon (top-right)
    if speaking:
        # Pixel speech waves
        w_col = _shade(glow, 1.5)
        for d in (0, 3):
            c.vline(49 + d, 6, 11, w_col)
    elif thinking:
        # Classic PMD '...' thought dots
        for dx in (44, 48, 52):
            c.rect(dx, 7, 2, 2, (255, 235, 110, 255))
    elif sleeping:
        c.hline(46, 51, 6, (180, 215, 255, 255))
        c.hline(46, 51, 10, (180, 215, 255, 255))

    return c.to_qimage()


# ── PNG / Spritesheet Exporter ───────────────────────────────────────────────

def export_character_sprites(character_id: str, out_dir: Optional[Path] = None) -> list[Path]:
    """Export crisp 512x512 nearest-neighbor PNGs + 4-frame animated spritesheet for a character."""
    chars = get_all_characters()
    bp = chars.get(character_id) or BUILTIN_CHARACTERS["ultron_mcu"]
    dest = out_dir or EXPORT_DIR
    dest.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []

    # 1. Gen 5 512x512 crisp PNG
    img_g5 = render_battle_sprite(bp, phase=0.2, speaking=True, mouth_open=0.5, gba_mode=False)
    p_g5 = dest / f"{bp['id']}_gen5.png"
    img_g5.scaled(512, 512, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation).save(str(p_g5))
    saved.append(p_g5)

    # 2. Gen 3 GBA 512x512 crisp PNG
    img_g3 = render_battle_sprite(bp, phase=0.0, speaking=False, gba_mode=True)
    p_g3 = dest / f"{bp['id']}_gen3_gba.png"
    img_g3.scaled(512, 512, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation).save(str(p_g3))
    saved.append(p_g3)

    # 3. Mystery Dungeon Portrait 448x448 PNG
    img_pmd = render_pmd_portrait(bp, phase=0.4, speaking=True, mouth_open=0.6)
    p_pmd = dest / f"{bp['id']}_pmd_portrait.png"
    img_pmd.scaled(448, 448, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation).save(str(p_pmd))
    saved.append(p_pmd)

    # 4. 4-Frame Animated Spritesheet (256x64 scaled 4x -> 1024x256)
    sheet = QImage(256, 64, QImage.Format.Format_RGBA8888)
    sheet.fill(Qt.GlobalColor.transparent)
    qp = QPainter(sheet)
    for frame_i in range(4):
        f_img = render_battle_sprite(
            bp,
            phase=frame_i * (math.pi / 2.0),
            mouth_open=(0.7 if frame_i % 2 == 1 else 0.0),
            speaking=(frame_i in (1, 3)),
        )
        qp.drawImage(frame_i * 64, 0, f_img)
    qp.end()
    p_sheet = dest / f"{bp['id']}_spritesheet_4f.png"
    sheet.scaled(1024, 256, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation).save(str(p_sheet))
    saved.append(p_sheet)

    return saved


# ── Live HUD Animated Centrepiece (`HoloPixelAvatar`) ────────────────────────

class HoloPixelAvatar:
    """
    60-FPS HUD centrepiece renderer for ULTRON / FRIDAY.
    Draws the active Marvel character in `combo`, `gen5`, `gen3`, or `pmd` mode
    with zero-blur nearest-neighbor pixel scaling, voice-reactive lip-sync,
    retro GBA status plates, and Mystery Dungeon dialogue portrait boxes.
    """

    def __init__(self):
        self._phase: float = 0.0
        self._amp_smooth: float = 0.0
        self._mouth_open: float = 0.0
        self._blink_timer: float = 3.2
        self._blink_left: float = 0.0
        self._speaking: bool = False
        self._muted: bool = False
        self._state: str = "LISTENING"

        self.character_id: str = "ultron_mcu"
        self.pixel_style: str = "combo"
        self.auto_persona_sync: bool = True
        self.reload_from_config()

    def reload_from_config(self) -> None:
        try:
            from memory.config_manager import get_pixel_avatar_config
            cfg = get_pixel_avatar_config()
            self.character_id = cfg.get("character_id", "ultron_mcu")
            self.pixel_style = cfg.get("pixel_style", "combo")
            self.auto_persona_sync = bool(cfg.get("auto_persona_sync", True))
        except Exception:
            pass

    def active_blueprint(self, assistant_name: str = "") -> dict[str, Any]:
        chars = get_all_characters()
        cid = self.character_id
        if self.auto_persona_sync and assistant_name:
            low = assistant_name.lower()
            if "friday" in low and cid in ("ultron_mcu", "ultron_hq"):
                cid = "friday_holo"
            elif "ultron" in low and cid == "friday_holo":
                cid = "ultron_mcu"
        return chars.get(cid) or BUILTIN_CHARACTERS["ultron_mcu"]

    def step(
        self,
        dt: float,
        amp: float,
        speaking: bool = False,
        muted: bool = False,
        state: str = "LISTENING",
        v_open: float = 0.0,
    ) -> None:
        dt = min(0.10, max(0.0, float(dt)))
        self._speaking = speaking
        self._muted = muted
        self._state = state

        rate = 1.9 if speaking else (1.3 if state in ("THINKING", "PROCESSING") else 0.85)
        self._phase += dt * rate
        self._amp_smooth = self._amp_smooth * 0.72 + float(amp) * 0.28

        if speaking:
            target_m = max(float(v_open or 0.0), min(1.0, self._amp_smooth * 3.4), 0.35 + 0.45 * abs(math.sin(self._phase * 6.5)))
        else:
            target_m = 0.0
        self._mouth_open = self._mouth_open * 0.55 + target_m * 0.45

        # Natural blink cycle every 2.8 - 4.6 seconds
        self._blink_timer -= dt
        if self._blink_timer <= 0.0:
            self._blink_left = 0.13
            self._blink_timer = 3.1 + (abs(math.sin(self._phase * 1.7)) * 1.6)
        if self._blink_left > 0.0:
            self._blink_left = max(0.0, self._blink_left - dt)

    def paint(
        self,
        p: QPainter,
        cx: float,
        cy: float,
        radius: float,
        w: float,
        band_h: float,
        main: QColor,
        acc: QColor,
        bg: QColor,
        name: str = "ULTRON",
        state: str = "LISTENING",
        speaking: bool = False,
        muted: bool = False,
    ) -> None:
        bp = self.active_blueprint(name)
        style = self.pixel_style if self.pixel_style in PIXEL_STYLES else "combo"
        sleeping = state == "SLEEPING" or muted
        thinking = state in ("THINKING", "PROCESSING")
        blink = self._blink_left > 0.0
        glow_q = QColor(bp.get("glow", "#5cebff"))

        p.save()
        # CRITICAL for authentic Pokémon pixel art: disable bilinear smoothing on pixmaps!
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)

        if style == "pmd":
            # Full-size centered Mystery Dungeon Portrait Frame
            box_s = int(min(radius * 1.85, band_h * 0.72, 260))
            box_s = max(112, (box_s // 56) * 56)
            self._draw_pmd_box(p, cx - box_s / 2, cy - box_s / 2 - 12, box_s, bp, glow_q, speaking, thinking, sleeping, blink)
            self._draw_gba_status_plate(p, cx, cy + box_s / 2 + 12, bp, glow_q, speaking, state)
            p.restore()
            return

        # Render 64x64 battle sprite (`gen5`, `gen3`, or `combo`)
        is_gba = style == "gen3"
        sprite_img = render_battle_sprite(
            bp,
            phase=self._phase,
            mouth_open=self._mouth_open,
            blink=blink,
            speaking=speaking,
            thinking=thinking,
            sleeping=sleeping,
            gba_mode=is_gba,
        )

        # Integer pixel scale (3x, 4x, or 5x of 64px -> 192, 256, 320px) for razor-sharp pixels!
        target_px = min(radius * 2.15, band_h * 0.76)
        scale_int = max(2, min(5, int(round(target_px / 64.0))))
        spr_size = 64 * scale_int
        spr_x = int(round(cx - spr_size / 2.0))
        spr_y = int(round(cy - spr_size / 2.0 - 12))

        # Pokémon Battle Arena Oval Pedestal beneath feet
        ped_y = spr_y + int(spr_size * 0.88)
        ped_rx = spr_size * 0.44
        ped_ry = spr_size * 0.11
        self._draw_pixel_pedestal(p, cx, ped_y, ped_rx, ped_ry, glow_q, is_gba, speaking)

        # Draw crisp scaled 64x64 sprite
        scaled_pix = QPixmap.fromImage(sprite_img).scaled(
            spr_size,
            spr_size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.FastTransformation,
        )
        p.drawPixmap(spr_x, spr_y, scaled_pix)

        # GBA / Pokédex Status Plate below pedestal
        self._draw_gba_status_plate(p, cx, ped_y + ped_ry + 16, bp, glow_q, speaking, state)

        # In `combo` ("Todos") mode: ALSO draw a live PMD expressive portrait inset!
        if style == "combo":
            pmd_s = 112  # 2x exact integer scale of 56x56
            px_box = min(w - pmd_s - 22, spr_x + spr_size + 12)
            py_box = max(14, spr_y + 6)
            if px_box + pmd_s <= w - 8:
                self._draw_pmd_box(p, px_box, py_box, pmd_s, bp, glow_q, speaking, thinking, sleeping, blink)

        p.restore()

    def _draw_pixel_pedestal(
        self,
        p: QPainter,
        cx: float,
        cy: float,
        rx: float,
        ry: float,
        glow_q: QColor,
        is_gba: bool,
        speaking: bool,
    ) -> None:
        """Stepped pixel-art Pokémon battle arena ring beneath the character's boots."""
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        pulse = 165 if speaking else 110
        outer = QColor(glow_q.red(), glow_q.green(), glow_q.blue(), pulse)
        inner = QColor(14, 22, 34, 215) if not is_gba else QColor(36, 78, 56, 225)
        rim = QColor(glow_q.red(), glow_q.green(), glow_q.blue(), 220)

        # Draw stepped pixel rings (authentic 16-bit look instead of smooth vector ellipse)
        step = 4
        for dy in range(int(-ry), int(ry) + 1, step):
            norm_y = dy / max(ry, 1.0)
            if abs(norm_y) > 1.0:
                continue
            span = int(rx * math.sqrt(max(0.0, 1.0 - norm_y * norm_y)))
            span = (span // step) * step
            p.fillRect(int(cx - span), int(cy + dy), span * 2, step, inner)
            p.fillRect(int(cx - span - step), int(cy + dy), step, step, rim)
            p.fillRect(int(cx + span), int(cy + dy), step, step, rim)
        p.fillRect(int(cx - rx * 0.65), int(cy - ry), int(rx * 1.3), step, outer)
        p.fillRect(int(cx - rx * 0.65), int(cy + ry - step), int(rx * 1.3), step, outer)
        p.restore()

    def _draw_pmd_box(
        self,
        p: QPainter,
        x: float,
        y: float,
        size: int,
        bp: dict[str, Any],
        glow_q: QColor,
        speaking: bool,
        thinking: bool,
        sleeping: bool,
        blink: bool,
    ) -> None:
        """Classic beveled Pokémon Mystery Dungeon portrait window."""
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        ix, iy = int(x), int(y)

        # Outer & inner pixel bevel frame
        border_col = glow_q if speaking else QColor(150, 175, 210)
        p.fillRect(ix - 6, iy - 6, size + 12, size + 12, QColor(12, 16, 26, 240))
        p.setPen(QPen(border_col, 2))
        p.drawRect(ix - 5, iy - 5, size + 9, size + 9)
        p.setPen(QPen(QColor(38, 48, 68), 2))
        p.drawRect(ix - 2, iy - 2, size + 3, size + 3)

        # Corner rivets
        for rx_c, ry_c in ((ix - 5, iy - 5), (ix + size + 1, iy - 5), (ix - 5, iy + size + 1), (ix + size + 1, iy + size + 1)):
            p.fillRect(rx_c, ry_c, 4, 4, border_col)

        pmd_img = render_pmd_portrait(
            bp,
            phase=self._phase,
            mouth_open=self._mouth_open,
            blink=blink,
            speaking=speaking,
            thinking=thinking,
            sleeping=sleeping,
        )
        pix = QPixmap.fromImage(pmd_img).scaled(
            size,
            size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.FastTransformation,
        )
        p.drawPixmap(ix, iy, pix)
        p.restore()

    def _draw_gba_status_plate(
        self,
        p: QPainter,
        cx: float,
        top_y: float,
        bp: dict[str, Any],
        glow_q: QColor,
        speaking: bool,
        state: str,
    ) -> None:
        """Retro Pokémon FireRed/Black-White battle nameplate with Types & Energy Bar."""
        p.save()
        pw, ph = 248, 42
        px = int(cx - pw / 2)
        py = int(top_y)

        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        p.fillRect(px, py, pw, ph, QColor(10, 14, 22, 228))
        p.setPen(QPen(glow_q if speaking else QColor(75, 92, 120), 2))
        p.drawRect(px, py, pw - 1, ph - 1)

        # Top line: Character Name + Lv.99
        p.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        p.setPen(QColor(245, 248, 255))
        p.drawText(QRectF(px + 8, py + 4, 165, 16), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, str(bp.get("name", "ULTRON")))

        lvl = bp.get("level", 99)
        p.setPen(QColor(248, 212, 72))
        p.drawText(QRectF(px + pw - 68, py + 4, 60, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"Lv.{lvl}")

        # Bottom line: Type badges + Pokémon HP/SYNC bar
        types_str = "/".join((bp.get("types") or ["AÇO"])[:2])
        p.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        p.setPen(glow_q.lighter(125))
        p.drawText(QRectF(px + 8, py + 22, 118, 15), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, f"[{types_str}]")

        # Retro HP / Voice Energy bar
        bar_x, bar_y, bar_w, bar_h = px + 132, py + 25, 106, 8
        p.fillRect(bar_x, bar_y, bar_w, bar_h, QColor(26, 32, 44))
        fill_ratio = 1.0 if not speaking else min(1.0, 0.55 + self._mouth_open * 0.45)
        bar_col = QColor(72, 240, 128) if state != "SLEEPING" else QColor(240, 180, 56)
        p.fillRect(bar_x + 1, bar_y + 1, int((bar_w - 2) * fill_ratio), bar_h - 2, bar_col)
        p.restore()
