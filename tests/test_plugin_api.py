"""PR #90: PluginAPI 待审核分类列表构建（_build_categories_list）。"""

import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from astrbot_plugin_meme_magpie import plugin_api
from astrbot_plugin_meme_magpie.plugin_api import PluginAPI


def _build_api(category_info):
    cfg = types.SimpleNamespace(get_category_info=lambda: category_info)
    plugin = types.SimpleNamespace(plugin_config=cfg)
    return PluginAPI(plugin)


@pytest.mark.asyncio
async def test_pending_stats_uses_real_config_capacity(monkeypatch):
    api = _build_api([])
    api.plugin.plugin_config.steal_pool_capacity = 40
    api.plugin.db_service = types.SimpleNamespace(count_pending=lambda: 40)
    monkeypatch.setattr(plugin_api, "jsonify", lambda data: data)
    result = await api.handle_pending_stats()

    assert result["stats"] == {"pending": 40, "capacity": 40, "paused": True}


@pytest.mark.asyncio
async def test_pending_categories_hide_zero_counts_but_keep_current_filter(monkeypatch):
    api = _build_api([
        {"key": "happy", "name": "开心"}, {"key": "angry", "name": "生气"},
        {"key": "sad", "name": "难过"},
    ])
    api.plugin.db_service = types.SimpleNamespace(
        get_pending_paginated=lambda **kwargs: ([], 0, {"happy": 3})
    )
    monkeypatch.setattr(plugin_api, "jsonify", lambda data: data)
    monkeypatch.setattr(plugin_api, "request", types.SimpleNamespace(
        args=types.SimpleNamespace(get=lambda key, default=None, **_: {
            "category": "angry", "q": "猫",
        }.get(key, default))
    ))

    result = await api.handle_list_pending()

    assert result["category_total"] == 3
    assert [(item["key"], item["count"]) for item in result["categories"]] == [
        ("happy", 3), ("angry", 0),
    ]


class TestBuildCategoriesList:
    def test_known_categories_with_zero_counts(self):
        api = _build_api(
            [
                {"key": "happy", "name": "开心", "desc": "快乐"},
                {"key": "angry", "name": "生气", "desc": "愤怒"},
            ]
        )
        result = api._build_categories_list({"happy": 3, "angry": 1})
        assert result == [
            {"key": "happy", "name": "开心", "count": 3},
            {"key": "angry", "name": "生气", "count": 1},
        ]

    def test_unknown_category_in_counts_is_appended(self):
        api = _build_api([{"key": "happy", "name": "开心", "desc": "快乐"}])
        result = api._build_categories_list({"happy": 2, "custom_x": 5})
        keys = [item["key"] for item in result]
        assert "custom_x" in keys
        custom = next(item for item in result if item["key"] == "custom_x")
        assert custom == {"key": "custom_x", "name": "custom_x", "count": 5}

    def test_sorted_by_count_desc(self):
        api = _build_api(
            [
                {"key": "happy", "name": "开心", "desc": ""},
                {"key": "sad", "name": "难过", "desc": ""},
                {"key": "angry", "name": "生气", "desc": ""},
            ]
        )
        result = api._build_categories_list({"happy": 1, "sad": 9, "angry": 4})
        assert [item["key"] for item in result] == ["sad", "angry", "happy"]
        assert [item["count"] for item in result] == [9, 4, 1]

    def test_empty_counts_returns_known_categories(self):
        api = _build_api([{"key": "happy", "name": "开心", "desc": ""}])
        result = api._build_categories_list({})
        assert result == [{"key": "happy", "name": "开心", "count": 0}]

    def test_empty_category_info_returns_counts_only(self):
        api = _build_api([])
        result = api._build_categories_list({"a": 2, "b": 1})
        assert result == [
            {"key": "a", "name": "a", "count": 2},
            {"key": "b", "name": "b", "count": 1},
        ]


class TestDashboardPrefs:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("theme", ["terminal", "bili"])
    async def test_page_override_persists_when_config_theme_changes(self, theme):
        store: dict = {}

        async def get_kv(key, default=None):
            return store.get(key, default)

        async def put_kv(key, value):
            store[key] = value

        config = types.SimpleNamespace(webui_theme="pixel")
        plugin = types.SimpleNamespace(
            plugin_config=config,
            get_kv_data=get_kv,
            put_kv_data=put_kv,
        )
        api = PluginAPI(plugin)
        loaded = await api._load_dashboard_prefs()
        assert loaded["theme"] == "pixel"
        assert loaded["view"] == "grid"

        updated = await api._update_dashboard_prefs({"theme": theme, "view": "list"})
        assert updated == {"theme": theme, "view": "list", "page_size": "auto"}
        loaded = await api._load_dashboard_prefs()
        assert loaded == updated
        assert store[api.DASHBOARD_PREFS_KEY]["theme"] == theme

        config.webui_theme = "dark"
        loaded = await api._load_dashboard_prefs()
        assert loaded == {"theme": theme, "view": "list", "page_size": "auto"}
        assert store[api.DASHBOARD_PREFS_KEY] == {
            "theme": theme,
            "view": "list",
        }

    @pytest.mark.asyncio
    async def test_saved_theme_does_not_require_config_snapshot(self):
        store = {"dashboard_prefs": {"theme": "auto", "view": "list"}}

        async def get_kv(key, default=None):
            return store.get(key, default)

        async def put_kv(key, value):
            store[key] = value

        plugin = types.SimpleNamespace(
            plugin_config=types.SimpleNamespace(webui_theme="pixel"),
            get_kv_data=get_kv,
            put_kv_data=put_kv,
        )
        api = PluginAPI(plugin)

        loaded = await api._load_dashboard_prefs()
        assert loaded == {"theme": "auto", "view": "list", "page_size": "auto"}
        assert store[api.DASHBOARD_PREFS_KEY] == {"theme": "auto", "view": "list"}

    @pytest.mark.asyncio
    async def test_empty_kv_read_uses_in_memory_saved_preferences(self):
        async def get_kv(_key, default=None):
            return default

        plugin = types.SimpleNamespace(
            plugin_config=types.SimpleNamespace(webui_theme="light"),
            get_kv_data=get_kv,
            _dashboard_prefs={"theme": "terminal", "view": "list"},
        )
        api = PluginAPI(plugin)

        assert await api._load_dashboard_prefs() == {
            "theme": "terminal",
            "view": "list",
            "page_size": "auto",
        }

    @pytest.mark.asyncio
    async def test_invalid_theme_update_keeps_valid_override(self):
        store: dict = {}

        async def get_kv(key, default=None):
            return store.get(key, default)

        async def put_kv(key, value):
            store[key] = value

        plugin = types.SimpleNamespace(
            plugin_config=types.SimpleNamespace(webui_theme="light"),
            get_kv_data=get_kv,
            put_kv_data=put_kv,
        )
        api = PluginAPI(plugin)
        await api._update_dashboard_prefs({"theme": "terminal"})

        updated = await api._update_dashboard_prefs({"theme": "not-a-theme"})
        assert updated["theme"] == "terminal"

    def test_normalize_theme_and_unknown(self):
        api = _build_api([])
        assert api._normalize_theme("dark") == "dark"
        assert api._normalize_theme("bili") == "bili"
        assert api._normalize_theme("midnight") == "auto"
        assert api._normalize_theme("nope") == "auto"
        assert api._normalize_view("list") == "list"
        assert api._normalize_view("other") == "grid"

    @pytest.mark.asyncio
    async def test_page_size_pref_validates_and_persists(self):
        store: dict = {}

        async def get_kv(key, default=None):
            return store.get(key, default)

        async def put_kv(key, value):
            store[key] = value

        plugin = types.SimpleNamespace(
            plugin_config=types.SimpleNamespace(webui_theme="light"),
            get_kv_data=get_kv,
            put_kv_data=put_kv,
        )
        api = PluginAPI(plugin)

        # 默认值是 auto，跟随窗口自适应
        assert (await api._load_dashboard_prefs())["page_size"] == "auto"

        updated = await api._update_dashboard_prefs({"page_size": "120"})
        assert updated["page_size"] == "120"
        assert store[api.DASHBOARD_PREFS_KEY]["page_size"] == "120"

        # 白名单外的值不覆盖已保存的合法档位
        updated = await api._update_dashboard_prefs({"page_size": "9999"})
        assert updated["page_size"] == "120"

        # 也接受 auto（回到自适应）
        updated = await api._update_dashboard_prefs({"page_size": "auto"})
        assert updated["page_size"] == "auto"

    def test_page_size_whitelist_covers_all_presets(self):
        api = _build_api([])
        assert api.VALID_PAGE_SIZES == frozenset({"auto", "60", "120", "240"})
