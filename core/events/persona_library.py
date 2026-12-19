"""Map the effective AstrBot persona to a character for this event only."""

from typing import Any

from astrbot.api import logger

from ..util.normalization import normalize_character_key
from .event_context import get_event_platform_name, unwrap_event

_EVENT_ATTR = "_magpie_persona_character"


def persona_bindings(cfg: Any) -> dict[str, str]:
    """An empty character explicitly selects shared images, unlike an absent binding."""
    result = {}
    for pair in getattr(cfg, "persona_character_map", []) or []:
        identity, sep, character = pair.partition("=")
        if sep and identity.strip():
            result.setdefault(identity.strip(), normalize_character_key(character))
    return result


def persona_choices(plugin: Any) -> list[dict[str, str | None]]:
    """Only expose names, never prompts or tools. Keep inactive bindings editable."""
    bindings = persona_bindings(plugin.plugin_config)
    ids = set(bindings)
    manager = getattr(getattr(plugin, "context", None), "persona_manager", None)
    for item in getattr(manager, "personas_v3", []) or []:
        name = str(item.get("name") or "").strip()
        if name and name != "[%None]" and "=" not in name:
            ids.add(name)
    return [{"id": name, "character": bindings.get(name)} for name in sorted(ids)]


async def prepare_persona_scope(plugin: Any, event: Any) -> None:
    cfg = getattr(plugin, "plugin_config", None)
    if not getattr(cfg, "persona_character_isolation", False) or event is None:
        return
    event = unwrap_event(event)
    key = ""
    try:
        selected, persona, webchat = await plugin.context.persona_manager.resolve_selected_persona(
            umo=event.unified_msg_origin, platform_name=get_event_platform_name(event)
        )
        if selected and selected != "[%None]" and (persona is not None or webchat):
            key = persona_bindings(cfg).get(selected, normalize_character_key(selected))
    except Exception as exc:
        logger.warning(f"[人格表情库] 解析失败，仅使用通用图 ({type(exc).__name__})")
    setattr(event, _EVENT_ATTR, key)


def character_allowed(plugin: Any, event: Any, entry: dict) -> bool:
    cfg = getattr(plugin, "plugin_config", None)
    if not getattr(cfg, "persona_character_isolation", False):
        return True
    key = normalize_character_key(entry.get("character"))
    return not key or key == getattr(unwrap_event(event), _EVENT_ATTR, "")
