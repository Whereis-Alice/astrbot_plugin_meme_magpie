"""WebUI 预览服务器（tests/web/test_server.py）的冒烟测试。

验证 mock 桥接注入、静态资源、API 形状与关键交互流（审核/上传/删除），
确保预览服务器与 views/dashboard 前端、plugin_api.py 的响应结构保持一致。
"""

import base64
import io
import re
import zipfile

import pytest

from tests.web.test_server import DASHBOARD_DIR, PLUGIN_BASE, PreviewState, create_app

try:
    from aiohttp.test_utils import TestClient, TestServer
except ImportError as exc:  # pragma: no cover
    pytest.skip(f"aiohttp 不可用，跳过 WebUI 预览测试: {exc}", allow_module_level=True)


def _png_base64(color=(200, 60, 60)) -> str:
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color).save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _client(state: PreviewState | None = None) -> TestClient:
    return TestClient(TestServer(create_app(state)))


@pytest.mark.asyncio
async def test_index_injects_bridge_and_i18n():
    async with _client() as client:
        resp = await client.get("/")
        assert resp.status == 200
        html = await resp.text()
        assert "window.AstrBotPluginView" not in html  # 桥接走外链脚本而非内联
        assert '<script src="/mock/bridge.js"></script>' in html
        assert "__MAGPIE_I18N__" in html
        assert '"zh-CN"' in html and '"en-US"' in html
        assert "./app.js" in html
        # 快速项：prod 构建 + favicon
        assert "./vendor/vue.global.prod.js" in html
        assert "cdn.jsdelivr.net/npm/vue" not in html
        assert (DASHBOARD_DIR / "vendor" / "vue.global.prod.js").is_file()
        assert 'rel="icon"' in html


@pytest.mark.asyncio
async def test_bridge_js_and_static_assets_served():
    async with _client() as client:
        bridge = await client.get("/mock/bridge.js")
        assert bridge.status == 200
        bridge_text = await bridge.text()
        for fn in ("window.AstrBotPluginView", "apiGet", "apiPost", "upload", "getLocale", "getI18n", "_files"):
            assert fn in bridge_text

        for path, keyword in (
            ("/app.js", "createApp"),
            ("/archive-upload.js", "uploadArchive"),
            ("/template.js", "TEMPLATE"),
            ("/app.css", "{"),
            ("/themes.css", '[data-theme="bili"]'),
            ("/bili.css", ".bili-featured"),
            ("/vendor/vue.global.prod.js", "Vue"),
        ):
            resp = await client.get(path)
            assert resp.status == 200, path
            assert await resp.text()

        logo = await client.get("/logo.png")
        assert logo.status == 200
        assert logo.content_type == "image/png"
        assert await logo.read()

        mascot = await client.get("/mascot.png")
        assert mascot.status == 200
        assert mascot.content_type == "image/png"
        assert await mascot.read()


def test_dashboard_third_party_assets_are_pinned():
    """CDN 资源必须钉死版本：@latest 会在上游改版时静默改掉界面。"""
    css = (DASHBOARD_DIR / "app.css").read_text(encoding="utf-8")
    assert "@latest" not in css

    index = (DASHBOARD_DIR / "index.html").read_text(encoding="utf-8")
    assert "cdn.jsdelivr.net" not in index


def test_light_theme_character_filter_bar_is_readable():
    """亮色主题的角色筛选栏不得沿用暗色工具栏渐变（深底 + 深字 = 看不见）。"""
    css = (DASHBOARD_DIR / "app.css").read_text(encoding="utf-8")
    selector = '[data-theme="light"] .character-filter-bar'
    start = css.index(selector)
    rule = css[start:css.index("}", start)]
    assert "background: var(--bg-elevated)" in rule
    assert "border-bottom-color: var(--glass-border)" in rule


def test_grid_does_not_prefetch_originals_on_hover():
    """issue #101：列表只渲染缩略图，hover 不得预取原图（大 GIF 会卡死）。"""
    template = (DASHBOARD_DIR / "template.js").read_text(encoding="utf-8")
    app_js = (DASHBOARD_DIR / "app.js").read_text(encoding="utf-8")
    assert '@mouseenter="loadOriginalImage' not in template
    assert "originalDataUrls[img.hash] || imageDataUrls[img.hash]" not in template
    assert "originalDataUrls[item.hash] || imageDataUrls[item.hash]" not in template
    assert "originalDataUrls[previewItem?.hash]" in template
    assert "if (img?.hash) loadOriginalImage(img.hash)" not in app_js
    assert "requestOriginalForPreview" in app_js


def test_terminal_theme_avoids_fullpage_compositing():
    """终端 主题不得用全屏 mix-blend / 图片 filter，避免详情弹窗合成卡死。"""
    css = (DASHBOARD_DIR / "app.css").read_text(encoding="utf-8")
    template = (DASHBOARD_DIR / "template.js").read_text(encoding="utf-8")
    start = css.find('[data-theme="terminal"]')
    assert start != -1
    terminal = css[start:]
    assert "mix-blend-mode" not in terminal
    assert "filter: contrast" not in terminal
    assert "html[data-theme=\"terminal\"]::after" not in css
    assert ".crt-chassis" in css
    assert ".crt-pip-tabs" in css
    assert ".crt-hud" in css
    assert "mascot.png" in css
    assert "crt-mascot" in template
    assert "THIEF-OS 3000 MK IV" in template
    assert "THIEF-OS UNIFIED OPERATING SYSTEM" in template
    assert "loadDashboardPrefs" in (DASHBOARD_DIR / "app.js").read_text(encoding="utf-8")


def test_server_theme_overrides_host_query_after_prefs_load():
    """AstrBot 必带的 ?theme=dark/light 只代表宿主状态，不能覆盖页面偏好。"""
    app_js = (DASHBOARD_DIR / "app.js").read_text(encoding="utf-8")
    prefs_block = app_js[app_js.index("const loadDashboardPrefs"):]
    assert "!readStored(THEME_STORAGE_KEY)" not in prefs_block
    assert "hasQueryTheme" not in prefs_block
    assert "requestRevision === themePreferenceRevision" in prefs_block
    assert "setThemeMode(resolveThemeValue(data.theme), false)" in prefs_block
    assert "hostThemeFromQuery" in app_js
    assert "themeMode = ref(resolveThemeValue(readStored" in app_js


def test_modal_overlays_guard_against_misclick_dismiss():
    """带表单的弹窗不能「手滑点一下外面就没了」，新加的弹窗也必须接上防误关钩子。"""
    template = (DASHBOARD_DIR / "template.js").read_text(encoding="utf-8")
    app_js = (DASHBOARD_DIR / "app.js").read_text(encoding="utf-8")

    tails = re.findall(r'class="modal-overlay"(.*?)>', template, re.DOTALL)
    # 保证下面的逐个检查没漏掉任何遮罩（比如有人写成 class="modal-overlay extra"）
    assert len(tails) == template.count("modal-overlay") >= 12

    guarded_keys: list[str] = []
    for tail in tails:
        key = re.search(r'data-modal-guard="(\w+)"', tail)
        if key is None:
            # 只有确认框 / 输入框允许点外面直接关：点外面等于「取消」，不会丢掉填了一半的内容
            handler = re.search(r'@click\.self="(\w+)"', tail)
            assert handler and handler.group(1) in {"onConfirmNo", "onPromptCancel"}, tail
            continue
        guarded_keys.append(key.group(1))
        assert '@pointerdown.capture="onOverlayPointerDown"' in tail, key.group(1)
        assert '@click.self="onOverlayClick($event, ' in tail, key.group(1)
        assert '@input.capture="onOverlayInput"' in tail, key.group(1)
        assert '@change.capture="onOverlayInput"' in tail, key.group(1)

    assert len(guarded_keys) == len(set(guarded_keys)), guarded_keys
    registered = set(re.findall(r"\{ key: '(\w+)', open: \w+, close: \w+ \}", app_js))
    assert registered == set(guarded_keys), (registered, guarded_keys)

    for name in ("onOverlayPointerDown", "onOverlayClick", "onOverlayInput"):
        # 模板用得到就必须 return 出去，否则 Vue 只会静默不生效
        assert re.search(rf"^\s+{name},$", app_js, re.M), name
    # 取消 / 保存编辑后要清掉「脏」标记，否则预览弹窗会变成点外面永远关不掉
    assert app_js.count("releaseModal('preview')") >= 2


@pytest.mark.asyncio
async def test_prefs_persist_theme_and_view():
    state = PreviewState(seed=False)
    async with _client(state) as client:
        before = await (await client.get(f"{PLUGIN_BASE}/prefs")).json()
        assert before["success"] is True
        assert before["theme"] == "auto"

        saved = await (await client.post(
            f"{PLUGIN_BASE}/prefs", json={"theme": "terminal", "view": "list"}
        )).json()
        assert saved == {"success": True, "theme": "terminal", "view": "list", "page_size": "auto"}

        again = await (await client.get(f"{PLUGIN_BASE}/prefs")).json()
        assert again["theme"] == "terminal"
        assert again["view"] == "list"
        assert again["page_size"] == "auto"

        paged = await (await client.post(
            f"{PLUGIN_BASE}/prefs", json={"page_size": "120"}
        )).json()
        assert paged["page_size"] == "120"

        bad_page = await (await client.post(
            f"{PLUGIN_BASE}/prefs", json={"page_size": "9999"}
        )).json()
        assert bad_page["page_size"] == "120"

        ignored = await (await client.post(
            f"{PLUGIN_BASE}/prefs", json={"theme": "not-a-theme"}
        )).json()
        assert ignored["theme"] == "terminal"


@pytest.mark.asyncio
async def test_health_and_stats_shapes():
    async with _client() as client:
        health = await client.get(f"{PLUGIN_BASE}/health")
        assert (await health.json())["status"] == "ok"

        stats = (await (await client.get(f"{PLUGIN_BASE}/stats")).json())["stats"]
        seeded = PreviewState(seed=True)
        assert stats == {
            "total": len(seeded.library),
            "categories": len({m["category"] for m in seeded.library}),
            "today": stats["today"],
        }
        assert isinstance(stats["today"], int)


@pytest.mark.asyncio
async def test_images_list_pagination_and_categories():
    async with _client() as client:
        data = (await (await client.get(f"{PLUGIN_BASE}/images?page=1&size=5")).json())
        assert data["success"] is True
        assert len(data["images"]) <= 5
        assert data["total"] > 0
        assert {"key", "name", "count"} <= set(data["categories"][0])
        counts_sum = sum(c["count"] for c in data["categories"])
        assert counts_sum == data["total"]

        # 第二页不与第一页重叠（种子数据足够多）
        page2 = (await (await client.get(f"{PLUGIN_BASE}/images?page=2&size=5")).json())
        hashes1 = {i["hash"] for i in data["images"]}
        hashes2 = {i["hash"] for i in page2["images"]}
        assert hashes1.isdisjoint(hashes2)


@pytest.mark.asyncio
async def test_images_search_filter_by_query():
    async with _client() as client:
        all_items = (await (await client.get(f"{PLUGIN_BASE}/images?page=1&size=100")).json())
        target = next(m for m in all_items["images"] if m["tags"])
        keyword = target["tags"][0]

        found = (await (await client.get(f"{PLUGIN_BASE}/images?page=1&size=100&q={keyword}")).json())
        assert found["total"] >= 1
        assert any(m["hash"] == target["hash"] for m in found["images"])

        by_cat = (await (await client.get(f"{PLUGIN_BASE}/images?category={target['category']}")).json())
        assert all(m["category"] == target["category"] for m in by_cat["images"])


@pytest.mark.asyncio
async def test_thumbnail_and_image_data_return_data_urls():
    async with _client() as client:
        listing = (await (await client.get(f"{PLUGIN_BASE}/images?page=1&size=1")).json())
        img_hash = listing["images"][0]["hash"]

        thumb = (await (await client.get(f"{PLUGIN_BASE}/thumbnail?hash={img_hash}&size=120")).json())
        assert thumb["success"] is True
        assert thumb["url"].startswith("data:image/png;base64,")

        original = (await (await client.get(f"{PLUGIN_BASE}/image-data?hash={img_hash}")).json())
        assert original["success"] is True
        assert original["url"].startswith("data:image/png;base64,")

        missing = (await (await client.get(f"{PLUGIN_BASE}/thumbnail?hash=nope")).json())
        assert missing["success"] is False


@pytest.mark.asyncio
async def test_pending_list_stats_and_approve_flow():
    state = PreviewState(seed=True)
    async with _client(state) as client:
        before_total = (await (await client.get(f"{PLUGIN_BASE}/stats")).json())["stats"]["total"]

        pending = (await (await client.get(f"{PLUGIN_BASE}/pending?page=1&size=10")).json())
        assert pending["success"] is True
        first_id = pending["images"][0]["id"]
        pending_before = len(state.pending)

        pstats = (await (await client.get(f"{PLUGIN_BASE}/pending/stats")).json())["stats"]
        assert pstats == {"pending": pending_before, "capacity": 200, "paused": False}

        approved = (await (await client.post(
            f"{PLUGIN_BASE}/pending/approve", json={"id": first_id}
        )).json())
        assert approved["success"] is True and approved["approved"] == 1

        after_total = (await (await client.get(f"{PLUGIN_BASE}/stats")).json())["stats"]["total"]
        assert after_total == before_total + 1
        assert len(state.pending) == pending_before - 1

        missing = (await (await client.post(
            f"{PLUGIN_BASE}/pending/approve", json={"id": 999999}
        )).json())
        assert missing["success"] is False


@pytest.mark.asyncio
async def test_pending_update_then_reject_with_blacklist():
    state = PreviewState(seed=True)
    async with _client(state) as client:
        pending = (await (await client.get(f"{PLUGIN_BASE}/pending?page=1&size=1")).json())
        row = pending["images"][0]
        pid = row["id"]

        updated = (await (await client.post(
            f"{PLUGIN_BASE}/pending/update",
            json={"id": pid, "desc": "改过的描述", "tags": ["新标签"], "scope_mode": "local"},
        )).json())
        assert updated["success"] is True
        assert updated["item"]["desc"] == "改过的描述"
        assert updated["item"]["tags"] == ["新标签"]

        bad_cat = (await (await client.post(
            f"{PLUGIN_BASE}/pending/update", json={"id": pid, "category": "nope"}
        )).json())
        assert bad_cat["success"] is False

        rejected = (await (await client.post(
            f"{PLUGIN_BASE}/pending/reject", json={"id": pid, "blacklist": True}
        )).json())
        assert rejected == {"success": True, "deleted": 1, "blacklisted": 1}
        assert row["hash"] in state.blacklist


@pytest.mark.asyncio
async def test_library_update_scope_validation_delete():
    async with _client() as client:
        listing = (await (await client.get(f"{PLUGIN_BASE}/images?page=1&size=50")).json())
        item = listing["images"][0]

        ok = (await (await client.post(
            f"{PLUGIN_BASE}/images/update",
            json={"hash": item["hash"], "desc": "更新后的描述", "is_favorite": True},
        )).json())
        assert ok["success"] is True

        refreshed = (await (await client.get(f"{PLUGIN_BASE}/images?page=1&size=50&q=更新后的描述")).json())
        hit = next(m for m in refreshed["images"] if m["hash"] == item["hash"])
        assert hit["is_favorite"] is True

        # 无 origin_target 时设为 local 应报错（与 plugin_api 行为一致）
        local_fail = (await (await client.post(
            f"{PLUGIN_BASE}/images/update", json={"hash": item["hash"], "scope_mode": "local"}
        )).json())
        assert local_fail == {"success": False, "error": "Origin target missing"}

        deleted = (await (await client.post(
            f"{PLUGIN_BASE}/images/delete", json={"hash": item["hash"]}
        )).json())
        assert deleted["success"] is True and deleted["count"] == 1

        gone = (await (await client.get(f"{PLUGIN_BASE}/images?q={item['hash']}&page=1&size=50")).json())
        assert gone["total"] == 0


@pytest.mark.asyncio
async def test_batch_operations_move_scope_favorite_delete():
    async with _client() as client:
        listing = (await (await client.get(f"{PLUGIN_BASE}/images?page=1&size=3")).json())
        hashes = [m["hash"] for m in listing["images"]][:2]

        moved = (await (await client.post(
            f"{PLUGIN_BASE}/images/batch-move", json={"hashes": hashes, "category": "troll"}
        )).json())
        assert moved["success"] is True and moved["count"] == 2

        scoped = (await (await client.post(
            f"{PLUGIN_BASE}/images/batch-scope", json={"hashes": hashes, "scope_mode": "public"}
        )).json())
        assert scoped["success"] is True and scoped["skipped"] == 0

        fav = (await (await client.post(
            f"{PLUGIN_BASE}/images/batch-favorite", json={"hashes": hashes, "favorite": True}
        )).json())
        assert fav["success"] is True and fav["count"] == 2

        deleted = (await (await client.post(
            f"{PLUGIN_BASE}/images/batch-delete", json={"hashes": hashes}
        )).json())
        assert deleted["success"] is True and deleted["count"] == 2


@pytest.mark.asyncio
async def test_upload_single_and_duplicate_detection():
    async with _client() as client:
        b64 = _png_base64()
        first = (await (await client.post(
            f"{PLUGIN_BASE}/images/upload",
            json={"base64": b64, "filename": "hello.png", "emotion": "shy", "tags": "测试,上传"},
        )).json())
        assert first["success"] is True
        assert first["image"]["category"] == "shy"

        duplicate = (await (await client.post(
            f"{PLUGIN_BASE}/images/upload",
            json={"base64": b64, "filename": "hello.png", "emotion": "shy"},
        )).json())
        assert duplicate["hash"] == first["hash"]

        empty = (await (await client.post(f"{PLUGIN_BASE}/images/upload", json={})).json())
        assert empty["success"] is False


@pytest.mark.asyncio
async def test_batch_upload_task_lifecycle():
    async with _client() as client:
        payload = {
            "_files": [
                {"key": "file", "name": "a.png", "base64": _png_base64((10, 180, 90))},
                {"key": "file", "name": "b.png", "base64": _png_base64((40, 80, 220))},
            ],
            "emotion": "love",
        }
        created = (await (await client.post(f"{PLUGIN_BASE}/images/batch-upload", json=payload)).json())
        assert created["success"] is True
        assert created["task_id"]

        status = (await (await client.get(
            f"{PLUGIN_BASE}/images/batch-upload-status?task_id={created['task_id']}"
        )).json())
        assert status["success"] is True
        assert status["status"] == "completed"
        assert status["processed"] == 2
        assert status["success_count"] == 2
        assert status["failed_count"] == 0

        unknown = (await (await client.get(
            f"{PLUGIN_BASE}/images/batch-upload-status?task_id=nope"
        )).json())
        assert unknown["success"] is False


@pytest.mark.asyncio
async def test_analyze_emotions_storage_scan_cleanup():
    async with _client() as client:
        analyzed = (await (await client.post(
            f"{PLUGIN_BASE}/analyze", json={"base64": _png_base64()}
        )).json())
        assert analyzed["success"] is True
        assert {"category", "tags", "desc"} <= set(analyzed)

        emotions = (await (await client.get(f"{PLUGIN_BASE}/emotions")).json())
        assert emotions["success"] is True and len(emotions["emotions"]) == 17

        scan = (await (await client.get(f"{PLUGIN_BASE}/storage/scan")).json())
        assert scan["success"] is True
        for section in ("stale_index", "orphan_files", "thumb_cache", "temp_files"):
            assert {"count", "bytes", "samples"} <= set(scan[section])

        cleanup = (await (await client.post(
            f"{PLUGIN_BASE}/storage/cleanup", json={"strategy": "balanced"}
        )).json())
        assert cleanup["success"] is True
        assert sum(int(v) for v in cleanup["removed"].values()) >= 0


@pytest.mark.asyncio
async def test_unknown_endpoint_returns_404_envelope():
    async with _client() as client:
        resp = await client.get(f"{PLUGIN_BASE}/definitely-not-a-route")
        assert resp.status == 404
        body = await resp.json()
        assert body["success"] is False


@pytest.mark.asyncio
async def test_image_hashes_snapshot_matches_filtered_list():
    """跨页全选拿到的 hash 快照必须与分页列表在同一筛选下保持一致。"""
    async with _client() as client:
        listing = (await (await client.get(f"{PLUGIN_BASE}/images?page=1&size=100")).json())
        target = next(m for m in listing["images"] if m["tags"])
        category = target["category"]

        hashes = (await (
            await client.get(f"{PLUGIN_BASE}/images/hashes?category={category}")
        ).json())
        assert hashes["success"] is True
        assert hashes["total"] == len(hashes["hashes"])

        by_cat = (await (
            await client.get(f"{PLUGIN_BASE}/images?page=1&size=200&category={category}")
        ).json())
        assert set(hashes["hashes"]) == {m["hash"] for m in by_cat["images"]}

        keyword = target["tags"][0]
        searched = (await (
            await client.get(f"{PLUGIN_BASE}/images/hashes?q={keyword}")
        ).json())
        assert target["hash"] in searched["hashes"]


@pytest.mark.asyncio
async def test_pending_ids_snapshot_matches_list():
    async with _client() as client:
        listing = (await (await client.get(f"{PLUGIN_BASE}/pending?page=1&size=100")).json())
        ids = (await (await client.get(f"{PLUGIN_BASE}/pending/ids")).json())
        assert ids["success"] is True
        assert set(ids["ids"]) == {m["id"] for m in listing["images"]}

        first = listing["images"][0]
        filtered = (await (
            await client.get(f"{PLUGIN_BASE}/pending/ids?category={first['category']}")
        ).json())
        assert set(filtered["ids"]) <= set(ids["ids"])
        assert first["id"] in filtered["ids"]


@pytest.mark.asyncio
async def test_clear_library_requires_confirm_and_keeps_pending():
    state = PreviewState(seed=True)
    pending_before = len(state.pending)
    async with _client(state) as client:
        refused = (await (await client.post(f"{PLUGIN_BASE}/images/clear", json={})).json())
        assert refused["success"] is False
        assert len(state.library) > 0

        cleared = (await (
            await client.post(f"{PLUGIN_BASE}/images/clear", json={"confirm": True})
        ).json())
        assert cleared["success"] is True
        assert cleared["deleted"] > 0

        stats = (await (await client.get(f"{PLUGIN_BASE}/stats")).json())["stats"]
        assert stats["total"] == 0
        # 清空图库不碰待审核池
        assert len(state.pending) == pending_before


def test_bulk_selection_ui_wiring():
    """模板、状态与接口路径三处必须接上，避免只有一半功能。"""
    template = (DASHBOARD_DIR / "template.js").read_text(encoding="utf-8")
    app_js = (DASHBOARD_DIR / "app.js").read_text(encoding="utf-8")

    for name in (
        "selectAllResults",
        "toggleSelectAllPage",
        "clearSelection",
        "clearAllImages",
        "selectAllPendingResults",
        "clearPendingSelection",
        "setPageSizeMode",
    ):
        assert name in template, name
        assert re.search(rf"^\s+{name},$", app_js, re.M), name

    for path in ("api/images/hashes?", "api/images/clear", "api/pending/ids?"):
        assert path in app_js, path

    # 每页条数下拉在两个区域都可用，且走同一份偏好
    assert template.count('class="page-size-select"') == 2
    assert "page_size" in app_js and "PAGE_SIZE_STORAGE_KEY" in app_js
    # 清空图库是双确认：确认框 + 手输 DELETE
    assert "pages.dashboard.prompt.clear_library" in app_js
    assert 'trim().toUpperCase() !== \'DELETE\'' in app_js


@pytest.mark.asyncio
async def test_export_endpoints_preview_flow():
    async with _client() as client:
        started = (await (
            await client.post(
                f"{PLUGIN_BASE}/images/export",
                json={"scope": "all", "include_pending": True, "include_blacklist": True},
            )
        ).json())
        assert started["success"] is True
        task = started["task"]
        assert task["status"] == "completed"
        assert task["library"] > 0
        assert task["pending"] > 0

        status = (await (
            await client.get(
                f"{PLUGIN_BASE}/images/export/status?task_id={task['task_id']}"
            )
        ).json())
        assert status["success"] is True
        assert status["task"]["task_id"] == task["task_id"]

        download = await client.get(
            f"{PLUGIN_BASE}/images/export/download?task_id={task['task_id']}"
        )
        assert download.status == 200
        body = await download.read()
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            assert "manifest.json" in archive.namelist()
            assert "magpie_export.json" in archive.namelist()


def test_backup_ui_wiring():
    """导出入口、备份导入选项与接口路径必须都接上。"""
    template = (DASHBOARD_DIR / "template.js").read_text(encoding="utf-8")
    app_js = (DASHBOARD_DIR / "app.js").read_text(encoding="utf-8")

    for name in (
        "exportOpen",
        "exportForm",
        "exportTask",
        "exportActive",
        "openExportModal",
        "closeExportModal",
        "startExport",
        "downloadExport",
    ):
        assert name in template, name
        assert re.search(rf"^\s+{name},$", app_js, re.M), name

    for path in (
        "api/images/export'",
        "api/images/export/status",
    ):
        assert path in app_js, path

    # 下载必须走桥接 download()（宿主代持正确基址），不能用绝对 URL 直接开新窗口
    assert "bridge.download('images/export/download'" in app_js
    assert ':href="exportTask.download_url"' not in template

    # 备份包识别与导入开关
    assert 'data-modal-guard="export"' in template
    assert "sourceInspection.backup" in template
    assert "merge_existing" in template and "restore_blacklist" in template
    assert "restore_pending" in app_js
