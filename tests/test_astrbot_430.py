"""Behaviour at the v4.30 platform, persona and decision boundaries."""

import asyncio
import base64
import io
import json
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock

import pytest
from PIL import Image as PILImage

from astrbot.api.message_components import Image
from astrbot_plugin_meme_magpie import plugin_api
from tests.test_vision_config import _build_config
from astrbot_plugin_meme_magpie.main import Main
from astrbot_plugin_meme_magpie.core.events.background_steal_queue import BackgroundStealQueue
from astrbot_plugin_meme_magpie.core.events.event_handler import EventHandler
from astrbot_plugin_meme_magpie.core.events.image_download_service import ImageDownloadService
from astrbot_plugin_meme_magpie.core.events.persona_library import prepare_persona_scope
from astrbot_plugin_meme_magpie.core.search.candidate_reranker import MemeCandidateReranker, MemeDecision
from astrbot_plugin_meme_magpie.core.search.meme_scope_service import MemeScopeService
from astrbot_plugin_meme_magpie.core.search.meme_smart_select_service import MemeSmartSelectService


def _lark_image():
    buf = io.BytesIO()
    PILImage.new("RGB", (5, 5), "blue").save(
        buf, "GIF", save_all=True, append_images=[PILImage.new("RGB", (5, 5), "red")]
    )
    img = Image()
    img.file = "base64://" + base64.b64encode(buf.getvalue()).decode("ascii")
    return img, buf.getvalue()


def test_lark_capture_opt_in_and_forced_staging(tmp_path):
    async def run():
        img, original = _lark_image()
        event = NS(get_platform_name=lambda: "lark", get_messages=lambda: [img])
        cfg = NS(get_event_target=lambda event: ("group", "abc"), audit_required=True)
        meta = Main._build_steal_tool_extra_meta(cfg, event, img.file)
        assert meta == {"origin_target": "group:abc", "source": "llm_tool"}
        plugin = NS(
            base_dir=tmp_path, steal_meme=True, plugin_config=cfg,
            is_steal_enabled_for_event=lambda event: True, get_force_capture_entry=lambda event: None,
        )
        handler = EventHandler(plugin)
        handler._should_process_image = lambda: True
        queue = handler._background_queue = BackgroundStealQueue(plugin)
        queue.staging_dir.mkdir()
        queue._accepting = True
        await handler.on_message(event)
        assert queue._queue.empty()
        cfg.lark_steal_images = True
        await handler.on_message(event)
        job = queue._queue.get_nowait()
        assert job.to_pending and job.extra_meta["origin_target"] == "group:abc"
        assert Path(job.file_path).suffix == ".gif"
        assert Path(job.file_path).read_bytes() == original
        assert await queue.submit_force_capture_async([{"media_ref": img.file, "character": "alice"}]) == 1
        forced = queue._force_backlog[0]
        assert not forced.to_pending and forced.character == "alice"
        assert Path(forced.file_path).read_bytes() == original
        assert await queue.submit_force_capture_async([{"media_ref": "base64://invalid!"}]) == 0
        assert len(list(queue.staging_dir.iterdir())) == 2
        temp, is_gif = await ImageDownloadService().download_original_image(img)
        assert is_gif and Path(temp).read_bytes() == original
        Path(temp).unlink()
        assert not await queue.submit_capture_async([{"media_ref": "base64://aGVsbG8="}])
        await queue.stop()
        assert not Path(forced.file_path).exists()

    asyncio.run(run())


def test_lark_delivers_original_file_when_qq_gif_conversion_is_enabled(tmp_path):
    path = tmp_path / "sticker.png"
    path.write_bytes(b"example")
    result = NS(file_image=lambda value: ("image", value))
    event = NS(get_platform_name=lambda: "lark", make_result=lambda: result, send=AsyncMock())
    service = MemeSmartSelectService(NS(send_meme_as_gif=True))
    assert asyncio.run(service.send_emoji_message(event, str(path))) == "file_image"
    event.send.assert_awaited_once_with(("image", str(path)))


def test_persona_mapping_respects_chat_scope_and_failure_clears_old_selection():
    cfg = NS(persona_character_isolation=True, persona_character_map=["alice_chat = ALICE"],
             get_event_target=lambda event: ("group", "a"))
    resolver = AsyncMock(return_value=("alice_chat", object(), False))
    plugin = NS(plugin_config=cfg, context=NS(persona_manager=NS(resolve_selected_persona=resolver)))
    event = NS(unified_msg_origin="qq:GroupMessage:a", get_platform_name=lambda: "aiocqhttp")
    allowed = MemeScopeService(plugin)._is_entry_allowed_for_event
    asyncio.run(prepare_persona_scope(plugin, event))
    resolver.assert_awaited_once_with(umo=event.unified_msg_origin, platform_name="aiocqhttp")
    assert allowed({"character": "alice"}, event)
    assert not allowed({"character": "bob"}, event)
    assert not allowed({"character": "alice", "scope_mode": "local", "origin_target": "group:b"}, event)
    resolver.side_effect = RuntimeError()
    asyncio.run(prepare_persona_scope(plugin, event))
    assert not allowed({"character": "alice"}, event)
    assert allowed({"character": ""}, event)
    cfg.persona_character_isolation = False
    assert allowed({"character": "bob"}, event)


@pytest.mark.parametrize("choice, provider", [("emoji_1", " review "), ("none", ""), ("forged", "  ")])
def test_native_decision_returns_only_visible_candidates(tmp_path, choice, provider):
    path = tmp_path / "private-name.png"
    path.write_bytes(b"image")
    decide = AsyncMock(return_value=NS(choice=choice))
    meta = {"hash": "hash", "desc": "hello", "source_url": "internal", "origin_target": "group:a"}
    plugin = NS(
        plugin_config=NS(enable_meme_rerank=True, meme_rerank_backend="decision",
                         meme_decision_provider_id=provider),
        base_dir=tmp_path, is_send_enabled_for_event=lambda event: True,
        db_service=NS(get_emoji=lambda key: meta),
        meme_selector=NS(
            smart_search=AsyncMock(return_value=[(str(path),), (str(path),)]),
            is_path_allowed_for_event=lambda path, event: True,
        ),
        context=NS(decision=NS(choose=decide), llm_generate=AsyncMock()),
    )
    result = asyncio.run(MemeCandidateReranker(plugin).choose(object(), "reply", "question"))
    assert result == {"none": MemeDecision(), "emoji_1": MemeDecision(str(path), "hash")}.get(choice)
    plugin.context.llm_generate.assert_not_awaited()
    args, kwargs = decide.await_args
    assert kwargs["provider_id"] == (provider.strip() or None)
    assert set(args[1]) == {"emoji_1", "none"}
    assert kwargs["state"] == {"assistant_reply": "reply", "user_message": "question"}
    payload = json.dumps([args, kwargs])
    assert "private-name" not in payload and "internal" not in payload and "group:a" not in payload


def test_image_number_selects_only_the_requested_message_component():
    plugin = Main.__new__(Main)
    first = Image()
    first.url = "https://example.test/1.png"
    second, _ = _lark_image()
    event = NS(get_messages=lambda: [object(), first, object(), second])

    def resolve(ref):
        return asyncio.run(plugin._resolve_steal_image_ref(event, ref, NS()))[0]

    assert resolve("image_1") == first.url
    assert resolve("image_2") == resolve(second.file) == second.file
    for invalid in ("image_0", "image_3", "image_-1", "base64://unknown"):
        assert not resolve(invalid)


def test_file_uri_resolves_only_a_message_image(tmp_path):
    image = Image()
    path = tmp_path / "图片 1.png"
    path.write_bytes(b"test")
    image.file = path.as_uri()
    event = NS(get_messages=lambda: [image])
    plugin = Main.__new__(Main)
    resolve = plugin._resolve_steal_image_ref
    assert asyncio.run(resolve(event, path.as_uri(), NS()))[0] == str(path)
    assert not asyncio.run(resolve(event, (tmp_path / "unrelated.png").as_uri(), NS()))[0]


def test_steal_cancellation_removes_download_before_processing(tmp_path):
    plugin = Main.__new__(Main)
    plugin.plugin_config = NS(steal_meme=True, llm_steal_param_mode="vlm_only")
    plugin.is_steal_enabled_for_event = lambda event: True
    plugin._precheck_image_file = lambda path: (True, "")
    plugin.index_manager = NS(load_index=AsyncMock(side_effect=asyncio.CancelledError))
    img, data = _lark_image()
    staged = tmp_path / "download.gif"
    staged.write_bytes(data)
    handler = NS(_download_to_temp=AsyncMock(return_value=(str(staged), True)))
    plugin._get_event_handler = lambda **kwargs: handler
    event = NS(get_messages=lambda: [img])
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(anext(plugin.steal_sticker(event, "image_1")))
    assert not staged.exists()


def test_persona_api_preserves_unedited_bindings_and_hides_prompts(monkeypatch, tmp_path):
    raw = {"persona_character_map": ["inactive=old"]}
    cfg = _build_config(monkeypatch, tmp_path, raw)
    manager = NS(personas_v3=[{"name": "Alice", "prompt": "private"}, {"name": "[%None]"}])
    api = plugin_api.PluginAPI(NS(
        plugin_config=cfg, context=NS(persona_manager=manager),
        db_service=NS(get_character_counts=lambda: {"cat": 1}),
    ))
    monkeypatch.setattr(plugin_api, "json_response", lambda data, status_code=200: (status_code, data))

    def call(changes=None):
        req = NS(method="GET" if changes is None else "POST",
                 json=AsyncMock(return_value={"enabled": True, "changes": changes}))
        monkeypatch.setattr(plugin_api, "request", req)
        return asyncio.run(api.handle_persona_bindings())

    assert call() == (200, {"success": True, "enabled": False, "personas": [
        {"id": "Alice", "character": None}, {"id": "inactive", "character": "old"},
    ]})
    for changes in ({"Alice": "unknown"}, {"Alice": "cat", "forged": ""}, {"Alice": []}):
        assert call(changes)[0] == 400
        assert raw["persona_character_map"] == ["inactive=old"]
        assert not cfg.persona_character_isolation
    for value in ("cat", "", None):
        status, body = call({"Alice": value})
        assert status == 200 and body["enabled"]
        assert body["personas"][0]["character"] == value
        assert raw["persona_character_map"] == ["inactive=old"] + (
            [] if value is None else ["Alice=" + value]
        )


def test_config_failed_save_rolls_back_raw_and_runtime_settings(monkeypatch, tmp_path):
    class FailingConfig(dict):
        def save_config(self, updates):
            self.update(updates)
            raise OSError("full")

    raw = FailingConfig(persona_character_map=["alice=cat"])
    cfg = _build_config(monkeypatch, tmp_path, raw)
    before = dict(raw)
    assert not cfg.update_config({"persona_character_isolation": True, "unknown_setting": 1})
    assert raw == before and not cfg.persona_character_isolation
    assert not cfg.update_config({"persona_character_isolation": True, "persona_character_map": []})
    assert raw == before and not cfg.persona_character_isolation
    assert cfg.persona_character_map == ["alice=cat"]
