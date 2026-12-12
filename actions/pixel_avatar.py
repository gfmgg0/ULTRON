"""
Marvel Pokémon Pixel Avatar control & generator action (`actions/pixel_avatar.py`).

Allows the user to switch between 14+ Marvel (MCU & Comics) pixel-art avatars,
change Pokémon pixel style (`combo`, `gen5`, `gen3`, `pmd`), generate brand-new
Marvel characters on demand, export PNG spritesheets, open the visual gallery,
or return to the 3D neural sphere.
"""
from __future__ import annotations

from typing import Any

from core import outcome
from core.pixel_avatars import (
    PIXEL_STYLE_LABELS,
    export_character_sprites,
    generate_custom_marvel_character,
    get_all_characters,
    resolve_character_id,
)
from memory.config_manager import get_pixel_avatar_config


def _normalize_style(raw: str) -> str:
    s = (raw or "").strip().lower()
    if not s:
        return ""
    if any(k in s for k in ("gba", "gen3", "gen 3", "firered", "emerald", "16-bit")):
        return "gen3"
    if any(k in s for k in ("pmd", "mystery", "retrato", "portrait", "dungeon")):
        return "pmd"
    if any(k in s for k in ("gen5", "gen 5", "black", "white", "ds")):
        return "gen5"
    if any(k in s for k in ("combo", "todos", "completo", "all")):
        return "combo"
    return ""


def pixel_avatar(
    parameters: dict[str, Any],
    player: Any = None,
    speak: Any = None,
    session_memory: Any = None,
) -> str:
    params = parameters or {}
    action = str(params.get("action") or "select").strip().lower()
    char_query = str(params.get("character") or "").strip()
    style_req = _normalize_style(str(params.get("style") or ""))

    cfg = get_pixel_avatar_config()
    cur_style = style_req or cfg["pixel_style"]

    if action == "open_gallery":
        if player and hasattr(player, "open_pixel_avatar_gallery"):
            player.open_pixel_avatar_gallery()
        return outcome.done("pixel_avatar_gallery", summary="Galeria de Avatares Marvel Pixel Pokémon aberta no HUD.")

    if action == "neural_sphere":
        if player and hasattr(player, "apply_pixel_avatar"):
            player.apply_pixel_avatar(cfg["character_id"], cur_style, activate_hud=False)
        return outcome.done("pixel_avatar_off", summary="HUD restaurado para a Esfera Neural 3D.")

    if action == "list":
        chars = get_all_characters()
        names = ", ".join(bp["name"] for bp in chars.values())
        return outcome.done(
            "pixel_avatar_list",
            count=len(chars),
            active_style=PIXEL_STYLE_LABELS.get(cfg["pixel_style"], cfg["pixel_style"]),
            characters=names,
        )

    if action == "export":
        cid = resolve_character_id(char_query) or cfg["character_id"]
        files = export_character_sprites(cid)
        return outcome.done(
            "pixel_avatar_export",
            character_id=cid,
            exported_files=len(files),
            folder=str(files[0].parent) if files else "",
        )

    if action == "generate":
        if not char_query:
            return outcome.failed("pixel_avatar_generate", "Informe o nome do personagem da Marvel a criar.")
        bp = generate_custom_marvel_character(char_query)
        export_character_sprites(bp["id"])
        if player and hasattr(player, "apply_pixel_avatar"):
            player.apply_pixel_avatar(bp["id"], cur_style, activate_hud=True)
        return outcome.done(
            "pixel_avatar_generate",
            character=bp["name"],
            universe=bp.get("universe", ""),
            types="/".join(bp.get("types") or []),
            style=cur_style,
            summary=f"Avatar pixelizado estilo Pokémon de {bp['name']} criado, exportado em PNG e ativado no HUD!",
        )

    # Default: `select` character and/or style
    cid = resolve_character_id(char_query) if char_query else cfg["character_id"]
    if char_query and cid is None:
        # Character isn't in built-ins yet -> synthesize it automatically!
        bp = generate_custom_marvel_character(char_query)
        cid = bp["id"]
    chars = get_all_characters()
    bp = chars.get(cid or "ultron_mcu") or chars["ultron_mcu"]
    if player and hasattr(player, "apply_pixel_avatar"):
        player.apply_pixel_avatar(bp["id"], cur_style, activate_hud=True)

    return outcome.done(
        "pixel_avatar_select",
        character=bp["name"],
        style=PIXEL_STYLE_LABELS.get(cur_style, cur_style),
        types="/".join(bp.get("types") or []),
        summary=f"Avatar pixelizado Pokémon alterado para {bp['name']} no estilo '{cur_style}'.",
    )


TOOL = {
    "name": "pixel_avatar",
    "description": (
        "Controls ULTRON's Pokémon-style Marvel (MCU & Comics) Pixel-Art Avatars on the HUD. "
        "Call this tool WHENEVER the user asks to:\n"
        "- Switch to a pixel/Pokémon Marvel avatar ('coloque o avatar do Wolverine', 'mudar avatar para Homem de Ferro pixelizado', 'ativar Doutor Destino', 'avatar do Homem-Aranha') -> action='select'\n"
        "- Change Pokémon pixel art style ('estilo Pokémon GBA', 'estilo Black/White Gen 5', 'modo Mystery Dungeon retrato', 'modo completo todos') -> action='select' with `style`\n"
        "- Create/generate a new Marvel character sprite ('crie um avatar pixelizado do Venom', 'gere o Motoqueiro Fantasma estilo Pokémon') -> action='generate'\n"
        "- Open the visual Marvel Avatar Gallery ('abrir galeria de avatares', 'mostrar personagens pixelizados') -> action='open_gallery'\n"
        "- Export character sprites/PNGs ('exportar sprite PNG') -> action='export'\n"
        "- List available Marvel avatars -> action='list'\n"
        "- Return from pixel avatar back to the 3D neural sphere ('voltar para a esfera neural') -> action='neural_sphere'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "enum": ["select", "generate", "open_gallery", "export", "list", "neural_sphere"],
                "description": "Operation to perform on the Marvel Pokémon Pixel Avatar system.",
            },
            "character": {
                "type": "STRING",
                "description": "Marvel character name (e.g. 'Ultron', 'Ultron HQ', 'Friday', 'Visão', 'Homem de Ferro', 'Capitão América', 'Thor', 'Homem-Aranha', 'Wolverine', 'Deadpool', 'Doutor Destino', 'Feiticeira Escarlate', 'Loki', 'Thanos', 'Venom', 'Motoqueiro Fantasma', etc.).",
            },
            "style": {
                "type": "STRING",
                "description": "Optional Pokémon style: 'combo' (todos), 'gen5' (Black/White), 'gen3' (GBA FireRed), or 'pmd' (Mystery Dungeon portrait).",
            },
        },
        "required": ["action"],
    },
    "handler": pixel_avatar,
}
