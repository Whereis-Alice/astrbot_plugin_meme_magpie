import asyncio
import base64
import binascii
import inspect
import os
import shutil
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image

from astrbot.api import logger
from astrbot.api.web import file_response, json_response, request

from .core.events.persona_library import persona_bindings, persona_choices
from .core.maintenance.backup_service import BackupService
from .core.processing.analysis_throttle import AnalysisThrottle, build_analysis_throttle
from .core.processing.vlm_call_service import VLMCallService
from .core.sources.archive_upload import ArchiveUploadService
from .core.sources.models import ExternalSourceError, ExternalSourceSecurityError
from .core.util.blacklist import add_blacklist_hash
from .core.util.category_paths import category_path, validate_category_key
from .core.util.normalization import (
    canonicalize_path,
    normalize_character_key,
    normalize_label_list,
    normalize_scope_mode,
)
from .core.util.safe_io import safe_remove_file

PLUGIN_NAME = "astrbot_plugin_meme_magpie"


class PluginAPI:
    """Backend API provider for plugin views."""

    ALLOWED_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")
    BATCH_TASK_TTL_SECONDS = 30 * 60
    # 这些状态下的任务仍在跑，不能被 TTL 清理掉。
    BATCH_ACTIVE_STATUSES = frozenset({"queued", "processing", "paused"})
    BATCH_PAUSE_POLL_SECONDS = 0.3
    BATCH_MAX_RESULTS_KEPT = 2000
    # 单次批量重新识别的硬上限，避免误点「全部」后排出十万级任务。
    REANALYZE_MAX_ITEMS = 5000
    REANALYZE_TARGETS = frozenset({"selected", "missing", "no_desc", "semantics", "all"})
    # 重新识别的作用范围：已入库表情库 / 待审核池。
    REANALYZE_SCOPES = frozenset({"library", "pending"})
    # 重新识别时允许模型回填的字段。分类要走文件移动和主键迁移，
    # 因此单独在 auto_category 分支里处理，不混进普通字段更新。
    REANALYZE_FIELDS = ("tags", "desc", "scenes", "overlay_text", "emotions")
    WORK_MAX_CHARS = 60
    DASHBOARD_PREFS_KEY = "dashboard_prefs"
    VALID_THEMES = frozenset({"auto", "dark", "light", "pixel", "terminal", "bili"})
    # WebUI 每页条数：auto = 按窗口自适应（旧行为），其余是固定档位。
    VALID_PAGE_SIZES = frozenset({"auto", "60", "120", "240"})
    # 备份导出任务：完成后保留多久（含下载文件），过期的任务与 zip 一起清掉
    EXPORT_TASK_TTL_SECONDS = 2 * 60 * 60
    EXPORT_TERMINAL_STATUSES = frozenset({"completed", "failed", "cancelled"})

    def __init__(self, plugin: Any) -> None:
        self.plugin = plugin
        self.batch_upload_tasks: dict[str, dict] = {}
        self.export_tasks: dict[str, dict] = {}
        self._export_task_handles: dict[str, asyncio.Task] = {}
        self._backup_service: BackupService | None = None
        self._archive_upload_service: ArchiveUploadService | None = None
        # 正式库改分类会移动文件并改主键路径。识别可以并发，但所有
        # categories/ 下的移动入口必须共用这把锁，否则并发请求可能同时
        # _unique_path() / move()，互相踩对方的落点。
        self._category_move_lock = asyncio.Lock()

    # ── Registration ──────────────────────────────────────────

    def register(self, context) -> None:
        routes: list[tuple[str, str, list[str]]] = [
            ("/images", "handle_list_images", ["GET"]),
            ("/images/hashes", "handle_image_hashes", ["GET"]),
            ("/image-data", "handle_image_data", ["GET"]),
            ("/serve-image", "handle_serve_image", ["GET"]),
            ("/thumbnail", "handle_thumbnail", ["GET"]),
            ("/images/upload", "handle_upload_image", ["POST"]),
            ("/images/clear", "handle_clear_images", ["POST"]),
            ("/images/update", "handle_update_image", ["POST"]),
            ("/images/delete", "handle_delete_image", ["POST"]),
            ("/images/batch-delete", "handle_batch_delete", ["POST"]),
            ("/images/batch-move", "handle_batch_move", ["POST"]),
            ("/images/batch-scope", "handle_batch_scope", ["POST"]),
            ("/images/batch-favorite", "handle_batch_favorite", ["POST"]),
            ("/images/batch-upload", "handle_batch_upload", ["POST"]),
            ("/images/batch-upload-status", "handle_batch_upload_status", ["GET"]),
            ("/images/batch-upload-control", "handle_batch_upload_control", ["POST"]),
            ("/images/export", "handle_export_start", ["POST"]),
            ("/images/export/status", "handle_export_status", ["GET"]),
            ("/images/export/download", "handle_export_download", ["GET"]),
            ("/images/batch-reanalyze", "handle_batch_reanalyze", ["POST"]),
            ("/images/reanalyze-scan", "handle_reanalyze_scan", ["GET"]),
            ("/images/missing-description", "handle_missing_description", ["GET"]),
            ("/images/scope-repair", "handle_scope_repair", ["POST"]),
            ("/analyze", "handle_analyze_image", ["POST"]),
            ("/storage/scan", "handle_storage_scan", ["GET"]),
            ("/storage/cleanup", "handle_storage_cleanup", ["POST"]),
            ("/stats", "handle_get_stats", ["GET"]),
            ("/pending", "handle_list_pending", ["GET"]),
            ("/pending/ids", "handle_pending_ids", ["GET"]),
            ("/pending/approve", "handle_pending_approve", ["POST"]),
            ("/pending/reject", "handle_pending_reject", ["POST"]),
            ("/pending/update", "handle_pending_update", ["POST"]),
            ("/pending/stats", "handle_pending_stats", ["GET"]),
            ("/categories", "handle_categories", ["GET", "POST"]),
            ("/categories/delete", "handle_delete_category", ["POST"]),
            ("/characters", "handle_characters", ["GET", "POST"]),
            ("/persona-bindings", "handle_persona_bindings", ["GET", "POST"]),
            ("/characters/delete", "handle_delete_character", ["POST"]),
            ("/images/batch-character", "handle_batch_character", ["POST"]),
            ("/works", "handle_works", ["GET"]),
            ("/images/batch-work", "handle_batch_work", ["POST"]),
            ("/emotions", "handle_get_emotions", ["GET"]),
            ("/health", "handle_health_check", ["GET"]),
            ("/prefs", "handle_prefs", ["GET", "POST"]),
            ("/vision-providers", "handle_vision_providers", ["GET", "POST"]),
            ("/sources", "handle_sources", ["GET", "POST"]),
            ("/sources/inspect", "handle_source_inspect", ["POST"]),
            ("/sources/import", "handle_source_import", ["POST"]),
            ("/sources/sync", "handle_source_sync", ["POST"]),
            ("/sources/jobs", "handle_source_job", ["GET"]),
            ("/sources/jobs/cancel", "handle_source_job_cancel", ["POST"]),
            ("/sources/jobs/control", "handle_source_job_control", ["POST"]),
            ("/sources/delete", "handle_source_delete", ["POST"]),
            ("/sources/upload", "handle_source_upload", ["POST"]),
            ("/sources/upload/chunked", "handle_source_chunked_upload", ["POST"]),
        ]
        for route, handler_name, methods in routes:
            handler = getattr(self, handler_name)
            context.register_web_api(
                f"/{PLUGIN_NAME}{route}",
                handler,
                methods,
                f"Plugin Page: {handler_name}",
            )

    # ── Helpers ───────────────────────────────────────────────

    @property
    def _data_dir(self) -> Path:
        return self.plugin.base_dir

    @property
    def _cache(self):
        return self.plugin.cache_service

    @property
    def _db(self):
        return getattr(self.plugin, "db_service", None)

    @property
    def _cfg(self):
        return self.plugin.plugin_config

    @property
    def _sources(self):
        return getattr(self.plugin, "source_service", None)

    def _get_index(self) -> dict[str, Any]:
        """从数据库读取完整索引；DB 不存在时返回空 dict。"""
        db = self._db
        if db:
            return db.get_index_cache_readonly()
        return {}

    def _build_full_index_snapshot(self) -> dict[str, Any]:
        """获取完整索引快照。"""
        db = self._db
        if db:
            return db.get_index_cache_readonly()
        return {}

    def _find_index_entry_by_hash(self, img_hash: str) -> tuple[str, dict[str, Any]] | None:
        db = self._db
        if db and hasattr(db, "get_emoji_by_hash"):
            found = db.get_emoji_by_hash(img_hash)
            if found:
                return found
        for path, meta in self._build_full_index_snapshot().items():
            if isinstance(meta, dict) and meta.get("hash") == img_hash:
                return path, dict(meta)
        return None

    def _invalidate_bm25(self) -> None:
        """写入操作后使 BM25 索引失效，下次搜索时强制重建。
        防止批量导入/删除/更新后 BM25 仍使用旧语料，导致新表情无法被检索到。
        """
        try:
            selector = getattr(self.plugin, "meme_selector", None)
            if selector is not None:
                selector._invalidate_bm25_index()
        except Exception as e:
            logger.debug(f"[BM25] 失效索引失败: {e}")

    async def _add_blacklist_hash(self, image_hash: str) -> bool:
        return await add_blacklist_hash(self.plugin, image_hash)

    async def _delete_index_paths(self, paths: list[str]) -> None:
        """通过 db_service 删除索引条目。"""
        db = self._db
        if db is None or not hasattr(db, "delete_paths"):
            logger.warning("[PluginAPI] DB 不可用，跳过索引删除")
            return
        await db.delete_paths(paths)
        self._invalidate_bm25()

    async def _update_index_path(self, path: str, updates: dict[str, Any]) -> bool:
        db = self._db
        if db is None or not hasattr(db, "update_path"):
            return False
        ok = await db.update_path(path, updates)
        if ok:
            self._invalidate_bm25()
        return ok

    async def _move_index_path(
        self,
        old_path: str,
        new_path: str,
        category: str,
        updates: dict[str, Any] | None = None,
    ) -> bool:
        db = self._db
        if db is None or not hasattr(db, "move_path"):
            return False
        ok = await db.move_path(old_path, new_path, category, updates or {})
        if ok:
            self._invalidate_bm25()
        return ok

    @staticmethod
    def _unique_path(target_dir: Path, filename: str) -> Path:
        candidate = target_dir / filename
        if not candidate.exists():
            return candidate
        stem = candidate.stem
        suffix = candidate.suffix
        counter = 1
        while True:
            candidate = target_dir / f"{stem}_{counter}{suffix}"
            if not candidate.exists():
                return candidate
            counter += 1

    def _get_category_keys(self) -> list[str]:
        cfg = getattr(self.plugin, "plugin_config", None)
        if cfg:
            raw = list(getattr(cfg, "categories", []) or [])
        else:
            raw = list(getattr(self.plugin, "categories", []) or [])
        seen: set[str] = set()
        keys: list[str] = []
        for item in raw:
            key = str(item or "").strip()
            if key and key not in seen:
                seen.add(key)
                keys.append(key)
        return keys

    @staticmethod
    def _normalize_character_key(value: str) -> str:
        return normalize_character_key(value)

    def _character_display(self, key: str) -> str:
        """角色归一 key → 展示名。写进提示词要用人能读的名字，不是内部 key。"""
        key = str(key or "").strip()
        if not key:
            return ""
        try:
            for item in self._cfg.get_character_info_list():
                if item.get("key") == key:
                    return str(item.get("name") or key)
        except Exception:
            pass
        return key

    def _known_facts(self, *, work: Any = None, character: Any = None) -> dict[str, str]:
        """把作品 / 角色整理成识别提示词的已知信息（空值自动丢弃）。"""
        known: dict[str, str] = {}
        work_text = self._normalize_work(work)
        if work_text:
            known["work"] = work_text
        char_text = self._character_display(
            self._normalize_character_key(str(character or ""))
        )
        if char_text:
            known["character"] = char_text
        return known

    def _build_characters_list(self, counts: dict[str, int] | None = None) -> list[dict]:
        counts = counts or {}
        result: list[dict] = []
        known: set[str] = set()
        for item in self._cfg.get_character_info_list():
            key = item["key"]
            known.add(key)
            result.append(
                {
                    "key": key,
                    "name": item["name"],
                    "desc": item.get("desc", ""),
                    "count": int(counts.get(key, 0) or 0),
                }
            )
        for key, count in counts.items():
            if key and key not in known:
                result.append({"key": key, "name": key, "desc": "", "count": int(count)})
        result.sort(key=lambda x: (-int(x.get("count") or 0), x["key"]))
        return result

    async def _refresh_embedding_for_path(
        self, path: str, *, old_path: str | None = None
    ) -> None:
        db = self._db
        if not db or not path:
            return
        try:
            smart = getattr(
                getattr(self.plugin, "meme_selector", None), "_smart_select_service", None
            )
            if smart and getattr(smart, "_embedding_service", None):
                service = smart._embedding_service
                # 先清旧路径，再清当前路径。当前记录可能在等待向量删除时
                # 又被别的移动请求迁走；删除完成后重新读 DB，路径已变就不插，
                # 避免把旧路径向量重新带回来。
                if old_path and old_path != path and not await service.delete_by_path(old_path):
                    logger.warning(
                        "[Embedding] 移动前旧向量未能删除，本次跳过重建，"
                        f"下次重启回填会按文本指纹自动修复: {old_path}"
                    )
                    return
                if not await service.delete_by_path(path):
                    logger.warning(
                        "[Embedding] 旧向量未能删除，本次跳过重建，"
                        f"下次重启回填会按文本指纹自动修复: {path}"
                    )
                    return
                try:
                    entry = db.get_emoji(path) or {}
                except Exception:
                    entry = {}
                if entry:
                    await service.insert_emoji(path, entry)
                smart._invalidate_embedding_index()
        except Exception as e:
            logger.debug(f"[Embedding] 角色更新后重建向量失败: {e}")
        self._invalidate_bm25()

    def _file_base64(self, file_path: str) -> str:
        with open(file_path, "rb") as f:
            raw = f.read()
        ext = Path(file_path).suffix.lower()
        mime_map = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".gif": "image/gif",
            ".webp": "image/webp",
            ".bmp": "image/bmp",
        }
        mime = mime_map.get(ext, "image/png")
        return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"

    @staticmethod
    def _split_csv(values: Any) -> list[str]:
        return normalize_label_list(values, allow_duplicates=True, csv_only=True)

    def _validate_emotion_labels(self, labels: list[str]) -> None:
        known = set(self._get_category_keys())
        invalid = sorted(set(labels) - known) if known else []
        if invalid:
            raise ValueError("情绪分类无效，请重新选择：" + "、".join(invalid))

    @staticmethod
    def _split_scenes(scene_raw: Any) -> list[str]:
        return normalize_label_list(scene_raw)

    @staticmethod
    def _norm_scope(scope_mode: object) -> str:
        return normalize_scope_mode(scope_mode) or "public"

    def _is_allowed_ext(self, ext: str) -> bool:
        return str(ext or "").lower() in self.ALLOWED_IMAGE_EXTS

    @staticmethod
    def _decode_base64_payload(value: str) -> bytes | None:
        if not value:
            return None
        b64_data = value.split(",", 1)[1] if "," in value else value
        try:
            return base64.b64decode(b64_data.strip(), validate=True)
        except (binascii.Error, ValueError):
            return None

    @staticmethod
    def _task_now() -> float:
        return time.time()

    def _prune_batch_upload_tasks(self) -> int:
        now = self._task_now()
        expired = []
        for task_id, task in self.batch_upload_tasks.items():
            if task.get("status") in self.BATCH_ACTIVE_STATUSES:
                continue
            done_at = float(task.get("completed_at") or task.get("updated_at") or 0)
            if done_at and now - done_at > self.BATCH_TASK_TTL_SECONDS:
                expired.append(task_id)
        for task_id in expired:
            self.batch_upload_tasks.pop(task_id, None)
        return len(expired)

    def _is_under_data_dir(self, path: Path) -> bool:
        try:
            path.resolve().relative_to(self._data_dir.resolve())
            return True
        except Exception:
            return False

    @staticmethod
    def _item_matches_search(item: dict, needle: str) -> bool:
        """索引兜底分支的关键词过滤，字段范围与 SQL 分支保持一致。"""
        if not needle:
            return True
        for key in ("desc", "category", "hash", "character", "work", "overlay_text",
                    "original_name", "source", "origin_target"):
            if needle in str(item.get(key, "") or "").lower():
                return True
        for key in ("tags", "scenes"):
            values = item.get(key) or []
            if isinstance(values, (list, tuple, set)):
                if any(needle in str(v).lower() for v in values):
                    return True
            elif needle in str(values).lower():
                return True
        return False

    @staticmethod
    def _optional_int(value: Any) -> int | None:
        """把前端传来的可选数字解析成 int；空串 / 非法值一律视为未指定。"""
        if value is None:
            return None
        text = str(value).strip()
        if not text:
            return None
        try:
            return int(float(text))
        except (TypeError, ValueError):
            return None

    def _batch_throttle_defaults(self) -> dict[str, int]:
        """批量识别调速参数的当前配置值，供 WebUI 预填输入框。"""
        return {
            "concurrency": max(
                1,
                min(
                    AnalysisThrottle.MAX_CONCURRENCY,
                    int(getattr(self._cfg, "batch_analyze_concurrency", 2) or 1),
                ),
            ),
            "rpm": max(
                0,
                min(
                    AnalysisThrottle.MAX_RPM,
                    int(getattr(self._cfg, "batch_analyze_rpm", 20) or 0),
                ),
            ),
            "max_concurrency": AnalysisThrottle.MAX_CONCURRENCY,
            "max_retries": max(0, int(getattr(self._cfg, "batch_analyze_max_retries", 3) or 0)),
        }

    @classmethod
    def _normalize_work(cls, value: Any) -> str:
        """归一作品名：折叠空白并限长；作品名是自由文本，不做别名映射。"""
        text = " ".join(str(value or "").split())
        return text[: cls.WORK_MAX_CHARS]

    @staticmethod
    def _norm_path_key(path) -> str:
        """归一化路径用于比较：统一分隔符并忽略大小写（Windows）。
        避免存储路径与磁盘遍历路径的大小写/分隔符差异，导致有效表情被
        误判为过期索引或孤儿文件，进而错删索引或清空自定义类别。
        """
        return canonicalize_path(path)

    @staticmethod
    def _file_stat(path: Path) -> dict[str, Any]:
        try:
            stat = path.stat()
            return {"path": str(path), "size": int(stat.st_size), "mtime": int(stat.st_mtime)}
        except OSError:
            return {"path": str(path), "size": 0, "mtime": 0}

    def _iter_files(self, root: Path, *, allowed_exts_only: bool = False) -> list[Path]:
        if not root.exists() or not root.is_dir():
            return []
        files: list[Path] = []
        for path in root.rglob("*"):
            try:
                if not path.is_file():
                    continue
                if allowed_exts_only and path.suffix.lower() not in self.ALLOWED_IMAGE_EXTS:
                    continue
                files.append(path)
            except OSError:
                continue
        return files

    def _build_storage_report(self, *, include_items: bool = False) -> dict[str, Any]:
        index = self._build_full_index_snapshot()
        indexed_paths = {
            self._norm_path_key(path)
            for path in index.keys()
            if isinstance(path, str)
        }
        stale_index = []
        for path in index.keys():
            if not isinstance(path, str):
                continue
            # 用 resolve() 规范化后再判断文件是否存在，避免因路径前缀/分隔符
            # 差异把真实存在的文件误判为过期索引（否则会删了索引却留下文件）。
            try:
                file_exists = Path(path).resolve().is_file()
            except Exception:
                file_exists = Path(path).is_file()
            if not file_exists:
                stale_index.append(self._file_stat(Path(path)))

        category_files = self._iter_files(self._data_dir / "categories", allowed_exts_only=True)
        orphan_files = [
            self._file_stat(path)
            for path in category_files
            if self._norm_path_key(path) not in indexed_paths
        ]

        thumb_files = [self._file_stat(path) for path in self._iter_files(self._data_dir / "thumb_cache")]
        temp_files = [self._file_stat(path) for path in self._iter_files(self._data_dir / "temp")]
        raw_files = [self._file_stat(path) for path in self._iter_files(self._data_dir / "raw")]

        def summary(items: list[dict[str, Any]]) -> dict[str, Any]:
            result = {
                "count": len(items),
                "bytes": sum(int(item.get("size", 0) or 0) for item in items),
                "samples": items[:20],
            }
            if include_items:
                result["items"] = items
            return result

        return {
            "success": True,
            "stale_index": summary(stale_index),
            "orphan_files": summary(orphan_files),
            "thumb_cache": summary(thumb_files),
            "temp_files": summary(temp_files),
            "raw_files": summary(raw_files),
        }

    async def _remove_report_files(self, items: list[dict[str, Any]]) -> int:
        removed = 0
        for item in items:
            path = Path(str(item.get("path", "")))
            if not path or not self._is_under_data_dir(path):
                continue
            try:
                if path.is_file():
                    ok = await safe_remove_file(str(path))
                    if ok:
                        removed += 1
            except Exception as e:
                logger.warning(f"cleanup file failed: {path}, {e}")
        return removed

    def _parse_upload_metadata(self, data: dict[str, Any]) -> dict[str, Any]:
        category = str(data.get("category", data.get("emotion", "")) or "").strip()
        tags = self._split_csv(data.get("tags", []))
        scenes = self._split_scenes(data.get("scenes", data.get("scene")))
        overlay_text = str(data.get("overlay_text", "") or "").strip()
        emotions = self._split_csv(data.get("emotions", []))
        scope_mode = self._norm_scope(data.get("scope_mode"))
        origin_target = str(data.get("origin_target", "") or "").strip()
        return {
            "category": category or "unknown",
            "tags": tags,
            "desc": str(data.get("desc", data.get("description", "")) or ""),
            "scenes": scenes,
            "overlay_text": overlay_text,
            "emotions": emotions,
            "scope_mode": scope_mode,
            "origin_target": origin_target,
            "character": self._normalize_character_key(str(data.get("character", "") or "")),
            "work": self._normalize_work(data.get("work", "")),
        }

    def _build_categories_list(self, counts: dict[str, int]) -> list[dict]:
        result: list[dict] = []
        if hasattr(self.plugin, "plugin_config"):
            for cat in self._cfg.get_category_info():
                key = cat["key"]
                result.append({"key": key, "name": cat["name"], "count": counts.get(key, 0)})
            known = {c["key"] for c in result}
            for cat_key, count in counts.items():
                if cat_key not in known:
                    result.append({"key": cat_key, "name": cat_key, "count": count})
        result.sort(key=lambda x: x["count"], reverse=True)
        return result

    def _count_favorites(self) -> int:
        db = self._db
        if db and hasattr(db, "count_favorites"):
            return int(db.count_favorites())
        return sum(
            1
            for meta in self._get_index().values()
            if isinstance(meta, dict) and bool(meta.get("is_favorite", 0))
        )

    def _build_image_item(self, path_str: str, meta: dict) -> dict | None:
        try:
            Path(path_str)
            return {
                "hash": meta.get("hash", ""),
                # 文件名是每张图真正唯一的标识：极少数情况下会出现两条记录 hash 相同
                # （早期去重漏判留下的），前端拿 hash 当列表 key 会让其中一张显示不出来。
                "file_name": Path(path_str).name,
                "category": meta.get("category", "unknown"),
                "tags": meta.get("tags", []),
                "desc": meta.get("desc", ""),
                "scenes": self._split_scenes(meta.get("scenes", [])),
                "scope_mode": self._norm_scope(meta.get("scope_mode")),
                "origin_target": str(meta.get("origin_target", "") or ""),
                "created_at": meta.get("created_at", 0),
                "is_favorite": bool(meta.get("is_favorite", 0)),
                "use_count": meta.get("use_count", 0) or 0,
                "last_used_at": meta.get("last_used_at", 0) or 0,
                # v5 元数据列（WebUI 预览面板展示）
                "width": meta.get("width"),
                "height": meta.get("height"),
                "format": meta.get("format"),
                "bytes": meta.get("bytes"),
                "add_method": meta.get("add_method"),
                "reviewed_at": meta.get("reviewed_at"),
                "source_url": meta.get("source_url"),
                "original_name": meta.get("original_name"),
                "overlay_text": str(meta.get("overlay_text", "") or ""),
                "emotions": self._split_csv(meta.get("emotions", [])),
                "character": str(meta.get("character", "") or ""),
                "work": str(meta.get("work", "") or ""),
                # 外部源导入的图会带 source/retention_class，前端据此打标并说明"不参与容量淘汰"
                "source": str(meta.get("source", "") or ""),
                "retention_class": str(meta.get("retention_class") or "native"),
            }
        except ValueError:
            return None

    async def _persist_image(
        self,
        *,
        file_content: bytes,
        file_ext: str,
        category: str,
        file_hash: str | None = None,
        tags: list[str] | None = None,
        desc: str = "",
        scenes: list[str] | None = None,
        scope_mode: str = "public",
        origin_target: str = "",
        overlay_text: str = "",
        emotions: list[str] | None = None,
        character: str = "",
        work: str = "",
    ) -> dict:
        final_cat = str(category or "").strip() or "unknown"
        ts = int(datetime.now().timestamp())
        filename = f"{ts}_{uuid.uuid4().hex[:8]}{file_ext}"
        cat_dir = self._cfg.ensure_category_dir(final_cat)
        file_path = cat_dir / filename
        await asyncio.to_thread(file_path.write_bytes, file_content)

        img_hash = file_hash or self._cache.compute_hash(file_content)
        data = {
            "hash": img_hash,
            "path": str(file_path),
            "category": final_cat,
            "tags": list(tags or []),
            "desc": str(desc or ""),
            "scenes": list(scenes or []),
            "overlay_text": str(overlay_text or ""),
            "emotions": list(emotions or []),
            "character": self._normalize_character_key(character),
            "work": self._normalize_work(work),
            "scope_mode": self._norm_scope(scope_mode),
            "origin_target": str(origin_target or "").strip(),
            "created_at": ts,
        }
        db = self._db
        if db and hasattr(db, "insert_batch"):
            inserted = await db.insert_batch([data])
            if inserted <= 0:
                try:
                    await safe_remove_file(str(file_path))
                finally:
                    raise RuntimeError("insert image metadata failed")
            self._invalidate_bm25()
        else:
            logger.warning("[PluginAPI] DB 不可用，无法插入图片元数据")
            raise RuntimeError("db_service unavailable for insert_batch")
        return {"hash": img_hash, "category": final_cat}

    # ── Image serving ─────────────────────────────────────────

    async def handle_serve_image(self):
        """直接服务图片文件（用于页面展示）。"""
        file_path = request.query.get("path", "")
        if not file_path or not os.path.isfile(file_path):
            return json_response({"success": False, "error": "文件不存在"}, status_code=404)
        try:
            Path(file_path).resolve().relative_to(self._data_dir.resolve())
        except ValueError:
            return json_response({"success": False, "error": "路径非法"}, status_code=403)
        return file_response(file_path)

    async def handle_image_data(self):
        """返回图片的 base64 data URL。"""
        image_hash = request.query.get("hash", "").strip()
        if not image_hash:
            return json_response({"success": False, "error": "缺少 hash"})
        file_path = None
        for path_str, meta in self._get_index().items():
            if isinstance(meta, dict) and meta.get("hash") == image_hash:
                file_path = path_str
                break

        if not file_path:
            db = self._db
            if db and hasattr(db, "get_pending_by_hash"):
                try:
                    pending_row = db.get_pending_by_hash(image_hash)
                except Exception:
                    pending_row = None
                if pending_row:
                    file_path = pending_row.get("path")

        if file_path and os.path.isfile(file_path):
            try:
                data_url = self._file_base64(file_path)
                return json_response({"success": True, "hash": image_hash, "url": data_url})
            except Exception as e:
                logger.warning(f"读取图片失败: {e}")
        return json_response({"success": False, "error": "图片未找到"})

    async def _get_or_create_thumbnail(
        self, img_hash: str, file_path: str, max_size: int = 300
    ) -> str:
        """生成或返回缓存的缩略图路径。"""
        thumb_dir = self._data_dir / "thumb_cache"
        thumb_path = thumb_dir / f"{img_hash}_{max_size}.jpg"

        if thumb_path.exists():
            return str(thumb_path)

        if not os.path.isfile(file_path):
            raise FileNotFoundError(file_path)

        thumb_dir.mkdir(parents=True, exist_ok=True)

        def _create() -> str:
            with Image.open(file_path) as img:
                try:
                    img.seek(0)
                except EOFError:
                    pass
                img.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
                if img.mode in ("RGBA", "LA"):
                    canvas = Image.new("RGB", img.size, (16, 16, 16))
                    canvas.paste(img, mask=img.split()[-1])
                    img = canvas
                elif img.mode != "RGB":
                    img = img.convert("RGB")
                img.save(thumb_path, "JPEG", quality=82, optimize=True)
            return str(thumb_path)

        return await asyncio.to_thread(_create)

    async def handle_thumbnail(self):
        """返回缩略图的 base64 data URL，用于列表展示。"""
        img_hash = request.query.get("hash", "").strip()
        max_size = request.query.get("size", 300, type=int)
        try:
            max_size = max(32, min(int(max_size or 300), 400))
        except (TypeError, ValueError):
            max_size = 300

        if not img_hash:
            return json_response({"success": False, "error": "缺少 hash"}, status_code=400)

        file_path = None
        for p, m in self._get_index().items():
            if isinstance(m, dict) and m.get("hash") == img_hash:
                file_path = p
                break

        # 回退：正式库未命中时查待审核池（审核区缩略图走此路径）
        if not file_path:
            db = self._db
            if db and hasattr(db, "get_pending_by_hash"):
                try:
                    pending_row = db.get_pending_by_hash(img_hash)
                except Exception:
                    pending_row = None
                if pending_row:
                    file_path = pending_row.get("path")

        if not file_path or not os.path.isfile(file_path):
            return json_response({"success": False, "error": "图片未找到"}, status_code=404)

        try:
            thumb_path = await self._get_or_create_thumbnail(
                img_hash, file_path, max_size
            )
            data_url = self._file_base64(thumb_path)
            return json_response({"success": True, "hash": img_hash, "url": data_url})
        except Exception as e:
            logger.warning(f"生成缩略图失败: {e}")
            return json_response({"success": False, "error": "缩略图生成失败"}, status_code=500)

    # ── List / Stats / Health ─────────────────────────────────

    async def handle_list_images(self):
        """返回分页图片列表和分类统计。"""
        try:
            page = request.query.get("page", 1, type=int)
            page_size = request.query.get("size", 50, type=int)
            cat_filter = request.query.get("category", None)
            search = str(request.query.get("q", "")).lower()
            sort_order = request.query.get("sort", "newest")
            favorite_only = request.query.get("favorite_only", "false").lower() == "true"
            character_filter = str(request.query.get("character", "") or "")
            work_filter = str(request.query.get("work", "") or "")

            db = self._db
            get_paginated = getattr(db, "get_emojis_paginated", None) if db else None

            if db and callable(get_paginated) and db.count_total() > 0:
                raw, total, cat_counts = get_paginated(
                    page=page,
                    page_size=page_size,
                    category=cat_filter,
                    sort_order=sort_order,
                    search_query=search if search else None,
                    favorite_only=favorite_only,
                    character=character_filter or None,
                    work=work_filter or None,
                    include_secondary=True,
                )
                images = [
                    item for item in (self._build_image_item(i["path"], i) for i in raw) if item
                ]
                cats = self._build_categories_list(cat_counts)
                char_counts = db.get_character_counts() if hasattr(db, "get_character_counts") else {}
                return json_response(
                    {
                        "success": True,
                        "total": total,
                        "page": page,
                        "size": page_size,
                        "images": images,
                        "categories": cats,
                        "characters": self._build_characters_list(char_counts),
                        "unassigned_character_count": int(char_counts.get("", 0) or 0),
                        "favorite_count": self._count_favorites(),
                    }
                )

            index = self._get_index()
            images: list[dict] = []
            cat_counts: dict[str, int] = {}

            for path_str, meta in index.items():
                if not Path(path_str).exists():
                    continue
                item = self._build_image_item(path_str, meta)
                if not item:
                    continue
                if search and not self._item_matches_search(item, search):
                    continue
                if favorite_only and not item.get("is_favorite"):
                    continue
                labels = {item["category"], *item["emotions"]}
                for cat in labels:
                    cat_counts[cat] = cat_counts.get(cat, 0) + 1
                if cat_filter and cat_filter not in labels:
                    continue
                item_character = str(item.get("character", "") or "")
                if character_filter == "__none__" and item_character:
                    continue
                if character_filter and character_filter != "__none__" and item_character != character_filter:
                    continue
                item_work = str(item.get("work", "") or "")
                if work_filter == "__none__" and item_work:
                    continue
                if work_filter and work_filter != "__none__" and item_work != work_filter:
                    continue
                images.append(item)

            images.sort(
                key=lambda x: (int(x.get("created_at", 0) or 0), str(x.get("hash", ""))),
                reverse=(sort_order != "oldest"),
            )

            total = len(images)
            start = (page - 1) * page_size
            paged = images[start : start + page_size]
            cats = self._build_categories_list(cat_counts)
            char_counts: dict[str, int] = {}
            for path_str, meta in index.items():
                if isinstance(meta, dict):
                    key = str(meta.get("character", "") or "")
                    char_counts[key] = char_counts.get(key, 0) + 1

            return json_response(
                {
                    "success": True,
                    "total": total,
                    "page": page,
                    "size": page_size,
                    "images": paged,
                    "categories": cats,
                    "characters": self._build_characters_list(char_counts),
                    "unassigned_character_count": int(char_counts.get("", 0) or 0),
                    "favorite_count": self._count_favorites(),
                }
            )
        except Exception as e:
            logger.error(f"Error listing images: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_image_hashes(self):
        """GET /images/hashes —— 只返回当前筛选条件下的全部 hash（跨页全选用）。

        过滤参数与 /images 完全一致，保证「列表里看到什么，全选就选中什么」；
        不走分页，只回 hash 列表，供前端做快照式全选。
        """
        try:
            cat_filter = request.query.get("category", None)
            search = str(request.query.get("q", "")).lower()
            favorite_only = request.query.get("favorite_only", "false").lower() == "true"
            character_filter = str(request.query.get("character", "") or "")
            work_filter = str(request.query.get("work", "") or "")

            db = self._db
            get_hashes = getattr(db, "get_emoji_hashes", None) if db else None
            if db and callable(get_hashes) and db.count_total() > 0:
                hashes = get_hashes(
                    category=cat_filter or None,
                    search_query=search if search else None,
                    favorite_only=favorite_only,
                    character=character_filter or None,
                    work=work_filter or None,
                    include_secondary=True,
                )
                return json_response({"success": True, "hashes": hashes, "total": len(hashes)})

            # 无 DB 时回退到索引扫描，过滤规则与 handle_list_images 保持一致
            hashes: list[str] = []
            for path_str, meta in self._get_index().items():
                if not Path(path_str).exists():
                    continue
                item = self._build_image_item(path_str, meta)
                if not item or not item.get("hash"):
                    continue
                if search and not self._item_matches_search(item, search):
                    continue
                if cat_filter and cat_filter not in {item["category"], *item["emotions"]}:
                    continue
                if favorite_only and not item.get("is_favorite"):
                    continue
                item_character = str(item.get("character", "") or "")
                if character_filter == "__none__" and item_character:
                    continue
                if (
                    character_filter
                    and character_filter != "__none__"
                    and item_character != character_filter
                ):
                    continue
                item_work = str(item.get("work", "") or "")
                if work_filter == "__none__" and item_work:
                    continue
                if work_filter and work_filter != "__none__" and item_work != work_filter:
                    continue
                hashes.append(str(item["hash"]))
            return json_response({"success": True, "hashes": hashes, "total": len(hashes)})
        except Exception as e:
            logger.error(f"列出图片 hash 失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_get_stats(self):
        try:
            index = self._get_index()
            today_start = (
                datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
            )
            today_count = sum(
                1
                for m in index.values()
                if isinstance(m, dict) and m.get("created_at", 0) >= today_start
            )
            cat_count = len(self._cfg.categories) if hasattr(self.plugin, "plugin_config") else 0
            # 描述为空＝识别失败/没识别过，WebUI 用这个数字给「识别失败检测」挂角标
            no_desc = sum(
                1 for m in index.values() if isinstance(m, dict) and self._missing_description(m)
            )
            return json_response(
                {
                    "success": True,
                    "stats": {
                        "total": len(index),
                        "categories": cat_count,
                        "today": today_count,
                        "no_desc": no_desc,
                    },
                }
            )
        except Exception as e:
            logger.error(f"Error getting stats: {e}")
            return json_response({"success": False, "error": str(e)})

    async def handle_health_check(self):
        return json_response({"success": True, "status": "ok", "service": "emoji-manager-webui"})

    def _normalize_theme(self, raw: Any) -> str:
        value = str(raw or "").strip()
        return value if value in self.VALID_THEMES else "auto"

    @staticmethod
    def _normalize_view(raw: Any) -> str:
        return "list" if str(raw or "").strip() == "list" else "grid"

    def _config_default_theme(self) -> str:
        cfg = getattr(self.plugin, "plugin_config", None)
        if cfg is None:
            return "auto"
        # 优先读 AstrBotConfig 实时值（_data 随配置保存立即更新），
        # PluginConfig 是插件初始化时的快照，改配置后不会自动刷新。
        data = getattr(cfg, "_data", None)
        if data is not None and hasattr(data, "get"):
            raw = data.get("webui_theme")
            if raw:
                return self._normalize_theme(raw)
        return self._normalize_theme(getattr(cfg, "webui_theme", "auto"))

    async def _await_maybe(self, value: Any) -> Any:
        if inspect.isawaitable(value):
            return await value
        return value

    async def _read_dashboard_prefs(self) -> dict[str, str]:
        stored: Any = None
        getter = getattr(self.plugin, "get_kv_data", None)
        if callable(getter):
            try:
                stored = await self._await_maybe(getter(self.DASHBOARD_PREFS_KEY, {}))
            except Exception as e:
                logger.debug(f"读取 WebUI 偏好失败: {e}")
                stored = None
        memory_prefs = getattr(self.plugin, "_dashboard_prefs", {}) or {}
        if not isinstance(stored, dict) or (not stored and isinstance(memory_prefs, dict)):
            stored = memory_prefs
        if not isinstance(stored, dict):
            stored = {}
        return dict(stored)

    def _resolve_dashboard_prefs(
        self,
        stored: dict[str, str],
        config_theme: str | None = None,
    ) -> dict[str, str]:
        config_theme = config_theme or self._config_default_theme()
        stored_theme = str(stored.get("theme") or "").strip()
        theme = stored_theme if stored_theme in self.VALID_THEMES else config_theme
        stored_page_size = str(stored.get("page_size") or "").strip().lower()
        return {
            "theme": self._normalize_theme(theme),
            "view": self._normalize_view(stored.get("view")),
            "page_size": stored_page_size if stored_page_size in self.VALID_PAGE_SIZES else "auto",
        }

    async def _load_dashboard_prefs(self) -> dict[str, str]:
        stored = await self._read_dashboard_prefs()
        return self._resolve_dashboard_prefs(stored)

    async def _save_dashboard_prefs(self, prefs: dict[str, str]) -> None:
        prefs = dict(prefs)
        setattr(self.plugin, "_dashboard_prefs", prefs)
        setter = getattr(self.plugin, "put_kv_data", None)
        if not callable(setter):
            return
        try:
            await self._await_maybe(setter(self.DASHBOARD_PREFS_KEY, prefs))
        except Exception as e:
            logger.warning(f"保存 WebUI 偏好失败: {e}")

    async def _update_dashboard_prefs(self, payload: dict[str, Any]) -> dict[str, str]:
        stored = await self._read_dashboard_prefs()
        config_theme = self._config_default_theme()

        if "theme" in payload:
            theme = str(payload.get("theme") or "").strip()
            if theme in self.VALID_THEMES:
                stored["theme"] = theme
        if "view" in payload:
            stored["view"] = self._normalize_view(payload.get("view"))
        if "page_size" in payload:
            page_size = str(payload.get("page_size") or "").strip().lower()
            if page_size in self.VALID_PAGE_SIZES:
                stored["page_size"] = page_size

        await self._save_dashboard_prefs(stored)
        return self._resolve_dashboard_prefs(stored, config_theme)

    async def handle_prefs(self):
        """WebUI 主题 / 视图 / 每页条数偏好：KV 持久化，配置变更会淘汰旧主题覆盖。"""
        if request.method == "GET":
            prefs = await self._load_dashboard_prefs()
            return json_response(
                {"success": True, **prefs, "batch_defaults": self._batch_throttle_defaults()}
            )

        payload = {}
        try:
            payload = await request.json() or {}
        except Exception:
            payload = {}
        if not isinstance(payload, dict):
            payload = {}
        current = await self._update_dashboard_prefs(payload)
        return json_response({"success": True, **current})

    async def handle_vision_providers(self):
        """Manage the same ordered vision chain exposed in AstrBot plugin settings."""
        config = self.plugin.plugin_config
        if request.method == "POST":
            try:
                payload = await request.json()
            except Exception:
                return json_response({"success": False, "error": "请求必须是 JSON 对象"}, status_code=400)
            if not isinstance(payload, dict):
                return json_response({"success": False, "error": "请求必须是 JSON 对象"}, status_code=400)
            primary = payload.get("vision_provider_id", "")
            fallbacks = payload.get("vision_provider_ids", [])
            if not isinstance(primary, str) or not isinstance(fallbacks, list) or not all(isinstance(item, str) for item in fallbacks):
                return json_response({"success": False, "error": "视觉模型必须是字符串，回退模型必须是字符串列表"}, status_code=400)
            chain = list(dict.fromkeys(item.strip() for item in [primary, *fallbacks] if item.strip()))
            updates = {"vision_provider_id": chain[0] if chain else "", "vision_provider_ids": chain[1:]}
            previous = {
                "vision_provider_id": config.vision_provider_id,
                "vision_provider_ids": list(config.vision_provider_ids),
            }
            try:
                persist = getattr(config, "update_config", None)
                if callable(persist):
                    saved = persist(updates)
                    if inspect.isawaitable(saved):
                        saved = await saved
                    if saved is False:
                        for key, value in previous.items():
                            setattr(config, key, value)
                        raise RuntimeError("视觉模型配置无法持久化")
                result = self.plugin.update_config(updates)
                if inspect.isawaitable(result):
                    await result
                config = self.plugin.plugin_config
                if config.vision_provider_id != updates["vision_provider_id"] or list(config.vision_provider_ids) != updates["vision_provider_ids"]:
                    raise RuntimeError("视觉模型配置未保存")
            except Exception as exc:
                logger.error(f"保存视觉模型配置失败: {exc}")
                return json_response({"success": False, "error": "保存视觉模型配置失败，请查看日志"}, status_code=500)
        service = VLMCallService(self.plugin)
        return json_response({
            "success": True,
            "providers": service._available_vision_providers(),
            "vision_provider_id": getattr(config, "vision_provider_id", ""),
            "vision_provider_ids": list(getattr(config, "vision_provider_ids", []) or []),
            "effective_provider_ids": await service._resolve_vision_providers(),
        })

    # ── External sources（外部表情包源）───────────────────────

    async def _source_json(self) -> dict[str, Any]:
        try:
            payload = await request.json() or {}
        except Exception:
            payload = {}
        if not isinstance(payload, dict):
            raise ExternalSourceError("request body must be a JSON object")
        return dict(payload)

    def _validate_source_pack_path(self, payload: dict[str, Any]) -> None:
        """本地包只允许读插件数据目录，避免面板调用变成任意文件读取。"""

        source_type = str(
            payload.get("source_type") or payload.get("type") or payload.get("kind") or ""
        ).lower()
        if not source_type and payload.get("path"):
            source_type = "meme_pack"
        if source_type not in {"pack", "meme_pack", "meme-manager", "meme_manager"}:
            return
        raw_path = payload.get("path") or payload.get("endpoint")
        if not raw_path:
            raise ExternalSourceError("pack source requires path")
        source_path = Path(str(raw_path)).expanduser().resolve()
        # 允许：本插件数据目录（含上传暂存区）与同级的其它插件数据目录（迁移场景）
        allowed_roots = [self._data_dir.resolve(), self._data_dir.parent.resolve()]
        if not any(self._path_is_under(source_path, root) for root in allowed_roots):
            raise ExternalSourceSecurityError(
                "pack path must be inside AstrBot plugin data; upload the archive first"
            )

    @staticmethod
    def _path_is_under(path: Path, root: Path) -> bool:
        try:
            path.relative_to(root)
            return True
        except ValueError:
            return False

    async def _resolve_source_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        """只带 source_id 时用登记表里的描述符补全，前端不必回传敏感字段。"""

        service = self._sources
        if service is None:
            raise ExternalSourceError("source service is unavailable")
        source_id = str(payload.get("source_id") or "").strip()
        has_descriptor = any(
            payload.get(key)
            for key in ("source_type", "type", "kind", "path", "endpoint", "url", "repository", "repo")
        )
        if source_id and not has_descriptor:
            stored = service.source_spec(source_id)
            if not stored:
                raise ExternalSourceError("source was not found")
            stored.update(payload)
            payload = stored
        self._validate_source_pack_path(payload)
        return payload

    def _source_defaults(self) -> dict[str, Any]:
        cfg = self._cfg
        forced = bool(getattr(cfg, "content_filtration", False))
        return {
            "enabled": bool(getattr(cfg, "external_sources_enabled", True)),
            "review": bool(getattr(cfg, "external_source_default_review", False) or forced),
            "review_forced": forced,
            "allow_http": bool(getattr(cfg, "external_source_allow_http", False)),
            "max_items": int(getattr(cfg, "external_source_max_items", 2000)),
        }

    @staticmethod
    def _source_error_response(exc: Exception):
        status = 403 if isinstance(exc, ExternalSourceSecurityError) else 400
        return json_response({"success": False, "error": str(exc)}, status_code=status)

    @staticmethod
    def _service_unavailable():
        return json_response({"success": False, "error": "source service unavailable"}, status_code=503)

    async def handle_sources(self):
        """GET 列出已登记/自动发现的源；POST 登记一个描述符。"""
        service = self._sources
        if service is None:
            return self._service_unavailable()
        try:
            if request.method == "GET":
                return json_response(
                    {
                        "success": True,
                        "sources": service.list_sources(),
                        "defaults": self._source_defaults(),
                        # 刷新页面丢了 job_id 也能重新接上正在跑的导入
                        "job": service.active_job(),
                    }
                )
            payload = await self._resolve_source_payload(await self._source_json())
            source = await service.register(payload)
            return json_response({"success": True, "source": source})
        except (ExternalSourceError, OSError, ValueError) as exc:
            return self._source_error_response(exc)

    async def handle_source_inspect(self):
        """预检：只读清单，不写库不落盘。"""
        service = self._sources
        if service is None:
            return self._service_unavailable()
        try:
            payload = await self._resolve_source_payload(await self._source_json())
            inspection = await service.inspect_dict(payload)
            return json_response({"success": True, "inspection": inspection})
        except (ExternalSourceError, OSError, ValueError) as exc:
            return self._source_error_response(exc)

    async def handle_source_import(self):
        """开始后台导入（预检与前端看到的是同一套校验）。"""
        service = self._sources
        if service is None:
            return self._service_unavailable()
        try:
            payload = await self._resolve_source_payload(await self._source_json())
            job = service.start_import(payload)
            return json_response({"success": True, "accepted": True, "job": job}, status_code=202)
        except (ExternalSourceError, OSError, ValueError) as exc:
            return self._source_error_response(exc)

    async def handle_source_sync(self):
        """按已登记的描述符再跑一次，用于拉取源的增量。"""
        service = self._sources
        if service is None:
            return self._service_unavailable()
        try:
            payload = await self._resolve_source_payload(await self._source_json())
            job = service.start_import(payload)
            return json_response({"success": True, "accepted": True, "job": job}, status_code=202)
        except (ExternalSourceError, OSError, ValueError) as exc:
            return self._source_error_response(exc)

    async def handle_source_job(self):
        """查进度：带 job_id 查指定任务，不带则返回当前活跃任务（可能为 null）。"""
        service = self._sources
        if service is None:
            return self._service_unavailable()
        job_id = str(request.query.get("job_id", "") or "").strip()
        if not job_id:
            return json_response({"success": True, "job": service.active_job()})
        job = service.get_job(job_id)
        if not job:
            return json_response({"success": False, "error": "source job not found"}, status_code=404)
        return json_response({"success": True, "job": job})

    async def handle_source_job_cancel(self):
        service = self._sources
        if service is None:
            return self._service_unavailable()
        try:
            payload = await self._source_json()
            cancelled = await service.cancel_job(str(payload.get("job_id") or ""))
            return json_response({"success": cancelled, "cancelled": cancelled})
        except ExternalSourceError as exc:
            return self._source_error_response(exc)

    async def handle_source_job_control(self):
        """暂停/继续导入：小机器上限速排查、让出带宽都用得上。"""
        service = self._sources
        if service is None:
            return self._service_unavailable()
        try:
            payload = await self._source_json()
            job_id = str(payload.get("job_id") or "").strip()
            action = str(payload.get("action") or "").strip().lower()
            if not job_id:
                raise ExternalSourceError("job_id is required")
            if action == "pause":
                ok = service.pause_job(job_id)
            elif action == "resume":
                ok = service.resume_job(job_id)
            else:
                raise ExternalSourceError("action must be pause or resume")
            return json_response({"success": ok, "job": service.get_job(job_id)})
        except ExternalSourceError as exc:
            return self._source_error_response(exc)

    async def handle_source_delete(self):
        """从登记表里忘掉一个源；已经导入的图片保持不动。"""
        service = self._sources
        if service is None:
            return self._service_unavailable()
        try:
            payload = await self._source_json()
            source_id = str(payload.get("source_id") or "").strip()
            if not source_id:
                raise ExternalSourceError("source_id is required")
            deleted = await service.delete_source(source_id)
            return json_response({"success": deleted, "deleted": deleted, "images_preserved": True})
        except ExternalSourceError as exc:
            return self._source_error_response(exc)

    async def handle_source_chunked_upload(self):
        """接收小块 JSON 上传，避开宿主整包上传的体积与超时限制。"""
        service = self._sources
        if service is None:
            return self._service_unavailable()
        try:
            payload = await self._source_json()
            if payload.get("action") == "start":
                if not bool(getattr(self._cfg, "external_sources_enabled", True)):
                    raise ExternalSourceError("external sources are disabled")
                await service.cleanup_staged_uploads()
            if self._archive_upload_service is None:
                self._archive_upload_service = ArchiveUploadService(service.import_dir / "uploads")
            result = await self._archive_upload_service.handle(
                payload,
                max_bytes=int(getattr(self._cfg, "external_source_max_archive_bytes", 1024**3)),
            )
            return json_response({"success": True, **result})
        except (ExternalSourceError, OSError, ValueError) as exc:
            return self._source_error_response(exc)

    async def handle_source_upload(self):
        """接收浏览器上传的表情包压缩包，落到暂存区后再预检。"""
        service = self._sources
        if service is None:
            return self._service_unavailable()
        try:
            try:
                await service.cleanup_staged_uploads()
            except Exception as cleanup_error:
                logger.debug(f"[Source] 上传前清理暂存归档失败: {cleanup_error}")
            files = await request.files()
            upload = files.get("file") if files is not None else None
            if upload is None:
                raise ExternalSourceError("archive file is required")
            filename = Path(str(getattr(upload, "filename", "") or "pack.zip")).name
            if Path(filename).suffix.lower() not in {".zip", ".meme-pack"}:
                raise ExternalSourceError("only ZIP or .meme-pack archives are accepted")
            max_bytes = int(
                getattr(self._cfg, "external_source_max_archive_bytes", 1024 * 1024 * 1024)
            )
            upload_dir = service.import_dir / "uploads"
            await asyncio.to_thread(upload_dir.mkdir, parents=True, exist_ok=True)
            target = upload_dir / f"{uuid.uuid4().hex}_{filename}"
            try:
                try:
                    await upload.save(target, max_bytes=max_bytes)
                except ValueError as exc:
                    raise ExternalSourceSecurityError("pack archive exceeds the byte limit") from exc
                inspection = await service.inspect_dict(
                    {"source_type": "meme_pack", "path": str(target)}
                )
            except Exception:
                await safe_remove_file(str(target))
                raise
            return json_response({"success": True, "path": str(target), "inspection": inspection})
        except (ExternalSourceError, OSError, ValueError) as exc:
            return self._source_error_response(exc)

    # ── Pending (待审核池) ────────────────────────────────────

    def _build_pending_item(self, row: dict[str, Any]) -> dict[str, Any] | None:
        """把 emoji_pending 行构造成前端 item（带 id 供审核定位）。"""
        try:
            path_str = str(row.get("path", "") or "")
            Path(path_str)
            return {
                "id": row.get("id"),
                "hash": str(row.get("hash", "") or ""),
                "category": str(row.get("category", "") or "unknown"),
                "tags": list(row.get("tags", []) or []),
                "desc": str(row.get("desc", "") or ""),
                "scenes": self._split_scenes(row.get("scenes", [])),
                "scope_mode": self._norm_scope(row.get("scope_mode")),
                "origin_target": str(row.get("origin_target", "") or ""),
                "source": str(row.get("source", "") or ""),
                "review_status": str(row.get("review_status", "pending") or "pending"),
                "created_at": int(row.get("created_at", 0) or 0),
                # v5 元数据列（与正式库 item 对齐，供审核区展示）
                "width": row.get("width"),
                "height": row.get("height"),
                "format": row.get("format"),
                "bytes": row.get("bytes"),
                "add_method": row.get("add_method"),
                "source_url": row.get("source_url"),
                "original_name": row.get("original_name"),
                "overlay_text": str(row.get("overlay_text", "") or ""),
                "emotions": self._split_csv(row.get("emotions", [])),
                "character": str(row.get("character", "") or ""),
                "work": str(row.get("work", "") or ""),
                "retention_class": str(row.get("retention_class") or "native"),
            }
        except (ValueError, TypeError):
            return None

    async def handle_list_pending(self):
        """GET /pending —— 分页返回待审核列表（分类筛选/搜索/sort=newest）。"""
        try:
            db = self._db
            if not db or not hasattr(db, "get_pending_paginated"):
                return json_response(
                    {
                        "success": True,
                        "images": [],
                        "total": 0,
                        "category_total": 0,
                        "categories": {},
                    }
                )

            page = request.query.get("page", 1, type=int)
            page_size = request.query.get("size", 50, type=int)
            category = request.query.get("category", None)
            search = str(request.query.get("q", "")).strip().lower()

            raw, total, cat_counts = db.get_pending_paginated(
                page=max(1, page),
                page_size=max(1, min(page_size, 200)),
                category=category if category else None,
                search_query=search if search else None,
            )
            images = [item for item in (self._build_pending_item(r) for r in raw) if item]
            return json_response(
                {
                    "success": True,
                    "images": images,
                    "total": total,
                    "category_total": sum(int(count) for count in cat_counts.values()),
                    "categories": [
                        item for item in self._build_categories_list(cat_counts)
                        if item["count"] > 0 or item["key"] == category
                    ],
                }
            )
        except Exception as e:
            logger.error(f"列出待审核失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_pending_ids(self):
        """GET /pending/ids —— 只返回当前筛选下的全部待审核 id（跨页全选用）。"""
        try:
            db = self._db
            get_ids = getattr(db, "get_pending_ids", None) if db else None
            if not db or not callable(get_ids):
                return json_response({"success": True, "ids": [], "total": 0})

            category = request.query.get("category", None)
            search = str(request.query.get("q", "")).strip().lower()
            ids = get_ids(
                category=category if category else None,
                search_query=search if search else None,
            )
            return json_response({"success": True, "ids": ids, "total": len(ids)})
        except Exception as e:
            logger.error(f"列出待审核 id 失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_pending_stats(self):
        """GET /pending/stats —— 供审核区顶部进度条。"""
        try:
            db = self._db
            pending = db.count_pending() if db and hasattr(db, "count_pending") else 0
            capacity = int(getattr(self._cfg, "steal_pool_capacity", 200))
            return json_response(
                {
                    "success": True,
                    "stats": {
                        "pending": pending,
                        "capacity": capacity,
                        "paused": pending >= capacity,
                    },
                }
            )
        except Exception as e:
            logger.error(f"待审核统计失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def _resolve_pending_ids(self, data: dict[str, Any]) -> list[int]:
        """支持 {id} 或 {ids:[...]} 两种入参，返回去重后的 int id 列表。"""
        raw = data.get("ids")
        if raw is None:
            single = data.get("id")
            raw = [single] if single is not None else []
        if not isinstance(raw, list):
            raw = []
        return list({int(i) for i in raw if i is not None})

    async def _approve_one(self, db, pending_id: int) -> tuple[bool, str]:
        """审核通过单条：pending 文件 → categories/，写 emoji+tag+scene，删 pending 行。

        原子性：文件 move 成功 → 写 emoji；emoji 写入失败 → 文件移回 pending，视为本次失败。
        embedding 在阶段 4 接入，此处不写向量。
        """
        row = db.get_pending(pending_id)
        if not row:
            return False, "pending not found"

        src_path = str(row.get("path", "") or "")
        if not src_path or not os.path.isfile(src_path):
            # 文件已丢失：清理孤儿 pending 行
            db.delete_pending(pending_id)
            return False, "pending file missing"

        category = str(row.get("category", "") or "").strip()
        known = set(self._cfg.get_vlm_categories() if hasattr(self._cfg, "get_vlm_categories") else (self._cfg.categories or []))
        if not category or category == "other" or category not in known:
            category = self._cfg.closest_category(category) if hasattr(self._cfg, "closest_category") else "confused"

        cat_path = src_path

        moved = False
        try:
            # 审核通过也是 categories/ 的写入入口：和其它分类移动共用锁，
            # 并用唯一目标名避免和已有文件撞名。
            async with self._category_move_lock:
                cat_dir = self._cfg.ensure_category_dir(category)
                cat_path = str(self._unique_path(cat_dir, os.path.basename(src_path)))
                if os.path.abspath(src_path) != os.path.abspath(cat_path):
                    await asyncio.to_thread(shutil.move, src_path, cat_path)
                moved = True

            emoji_entry: dict[str, Any] = {
                "path": cat_path,
                "hash": str(row.get("hash", "") or ""),
                "phash": row.get("phash") or "",
                "category": category,
                "desc": str(row.get("desc", "") or ""),
                "source": str(row.get("source", "") or ""),
                "origin_target": str(row.get("origin_target", "") or ""),
                "scope_mode": str(row.get("scope_mode", "public") or "public"),
                "created_at": int(time.time()),
                "use_count": 0,
                "last_used_at": 0,
                "reviewed_at": int(time.time()),
                "tags": list(row.get("tags", []) or []),
                "scenes": list(row.get("scenes", []) or []),
                "overlay_text": str(row.get("overlay_text", "") or ""),
                "emotions": list(row.get("emotions", []) or []),
                "character": str(row.get("character", "") or ""),
                # 上游漏了 work：审核通过会把待审核时填好的作品名丢掉，这里补上
                "work": str(row.get("work", "") or ""),
                "retention_class": str(row.get("retention_class") or "native"),
                # v5：从 pending 继承元数据（宽高/格式/字节/来源/入库方式）
                "source_url": row.get("source_url"),
                "original_name": row.get("original_name"),
                "width": row.get("width"),
                "height": row.get("height"),
                "format": row.get("format"),
                "bytes": row.get("bytes"),
                "add_method": row.get("add_method"),
            }
            inserted = await db.insert_batch([emoji_entry])
            if not inserted:
                raise RuntimeError("insert emoji returned 0")
            db.delete_pending(pending_id)

            # 外部源导入的图走审核时会换路径，这里同步溯源表，避免后续同步误判为"已消失"
            if hasattr(db, "promote_source_pending_path"):
                try:
                    await db.promote_source_pending_path(src_path, cat_path)
                except Exception as promote_err:
                    logger.debug(f"外部源溯源路径更新失败（不阻塞）: {promote_err}")

            # 审核通过后写入嵌入向量（仅在开启嵌入检索时，失败不阻塞）
            if getattr(self.plugin, "enable_embedding_search", True):
                try:
                    smart_service = getattr(getattr(self.plugin, "meme_selector", None), "_smart_select_service", None)
                    if smart_service and smart_service._embedding_service:
                        await smart_service._embedding_service.insert_emoji(cat_path, emoji_entry)
                        smart_service._invalidate_embedding_index()
                except Exception as embed_err:
                    logger.debug(f"审核通过后嵌入写入失败（不阻塞）: {embed_err}")

            return True, ""
        except Exception as e:
            # 回滚：把文件移回 pending 路径，保留 pending 行
            if moved and os.path.isfile(cat_path):
                try:
                    await asyncio.to_thread(shutil.move, cat_path, src_path)
                except Exception as rb:
                    logger.warning(f"审核回滚移动文件失败: {rb}")
            logger.error(f"审核通过失败 id={pending_id}: {e}", exc_info=True)
            return False, str(e)

    async def handle_pending_approve(self):
        """POST /pending/approve —— 批量通过 {id} 或 {ids:[]}。"""
        try:
            data = await request.json() or {}
            ids = await self._resolve_pending_ids(data)
            if not ids:
                return json_response({"success": False, "error": "缺少 id/ids"})

            db = self._db
            if not db:
                return json_response({"success": False, "error": "db 不可用"})

            approved = 0
            errors: list[str] = []
            for pending_id in ids:
                ok, msg = await self._approve_one(db, pending_id)
                if ok:
                    approved += 1
                elif msg and msg not in ("pending not found",):
                    errors.append(f"id={pending_id}: {msg}")

            # 审核通过后刷新 BM25 缓存索引
            try:
                selector = getattr(self.plugin, "meme_selector", None)
                if selector and hasattr(selector, "_invalidate_bm25_index"):
                    selector._invalidate_bm25_index()
            except Exception as e:
                logger.warning(f"审核后刷新缓存失败: {e}")

            return json_response(
                {
                    "success": approved > 0,
                    "approved": approved,
                    "errors": errors,
                }
            )
        except Exception as e:
            logger.error(f"审核通过失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_pending_reject(self):
        """POST /pending/reject —— 批量拒绝 {id} 或 {ids:[...], blacklist?:bool}。"""
        try:
            data = await request.json() or {}
            ids = await self._resolve_pending_ids(data)
            if not ids:
                return json_response({"success": False, "error": "缺少 id/ids"})
            blacklist = bool(data.get("blacklist", False))

            db = self._db
            if not db:
                return json_response({"success": False, "error": "db 不可用"})

            removed_rows = db.delete_pending_batch(ids)
            deleted = 0
            blacklisted = 0
            for r in removed_rows:
                p = str(r.get("path", "") or "")
                h = str(r.get("hash", "") or "")
                if p:
                    try:
                        if await safe_remove_file(p):
                            deleted += 1
                    except Exception as e:
                        logger.warning(f"拒绝时删除文件失败 {p}: {e}")
                if blacklist and h:
                    if await add_blacklist_hash(self.plugin, h):
                        blacklisted += 1
                    else:
                        logger.warning(f"拉黑失败 {h}")
            return json_response(
                {"success": True, "deleted": deleted, "blacklisted": blacklisted}
            )
        except Exception as e:
            logger.error(f"审核拒绝失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_pending_update(self):
        """POST /pending/update —— 修改一条 pending 的元数据（分类/描述/标签/场景/作用域）。"""
        try:
            data = await request.json() or {}
            try:
                pending_id = int(data.get("id") or 0)
            except (TypeError, ValueError):
                pending_id = 0
            if pending_id <= 0:
                return json_response({"success": False, "error": "缺少 id"})

            db = self._db
            if not db or not hasattr(db, "update_pending"):
                return json_response({"success": False, "error": "db 不可用"})

            # 字段白名单 + 类型归一化（与 update_pending 内部白名单一致）
            fields: dict[str, Any] = {}
            if "category" in data:
                category = str(data.get("category") or "").strip()
                if category and category in (self._cfg.categories or []):
                    fields["category"] = category
                elif category:
                    return json_response(
                        {"success": False, "error": f"分类无效: {category!r}"}
                    )
            if "desc" in data:
                fields["desc"] = str(data.get("desc") or "").strip()
            if "scope_mode" in data:
                fields["scope_mode"] = str(data.get("scope_mode") or "public").strip()
            if "tags" in data:
                tags_raw = data.get("tags")
                if isinstance(tags_raw, list):
                    fields["tags"] = [
                        str(t).strip() for t in tags_raw if str(t or "").strip()
                    ]
                else:
                    fields["tags"] = [
                        t.strip()
                        for t in str(tags_raw or "").split(",")
                        if t.strip()
                    ]
            if "scenes" in data:
                scenes_raw = data.get("scenes")
                if isinstance(scenes_raw, list):
                    fields["scenes"] = [
                        str(s).strip() for s in scenes_raw if str(s or "").strip()
                    ]
                else:
                    fields["scenes"] = [
                        s.strip()
                        for s in str(scenes_raw or "").split(",")
                        if s.strip()
                    ]
            if "character" in data:
                character = self._normalize_character_key(str(data.get("character") or ""))
                if character and character not in set(self._cfg.get_characters()):
                    return json_response({"success": False, "error": f"角色无效: {character}"})
                fields["character"] = character
            if "work" in data:
                fields["work"] = self._normalize_work(data.get("work"))
            if "overlay_text" in data:
                fields["overlay_text"] = str(data.get("overlay_text") or "").strip()
            if "emotions" in data:
                fields["emotions"] = normalize_label_list(data["emotions"], csv_only=True)

            if not fields:
                return json_response({"success": False, "error": "没有可更新字段"})

            async with self._category_move_lock:
                labels = fields.get("emotions", [])
                if "category" in fields:
                    labels = [fields["category"], *labels]
                self._validate_emotion_labels(labels)
                updated = await db.update_pending(pending_id, fields)
            if not updated:
                return json_response(
                    {"success": False, "error": "pending 不存在"}
                )

            return json_response({"success": True, "item": self._build_pending_item(updated)})
        except Exception as e:
            logger.error(f"待审核更新失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    # ── Upload / Update / Delete ──────────────────────────────

    async def handle_upload_image(self):
        try:
            files = await request.files()
            form = await request.form()
            file_content = None
            filename = "upload.png"
            metadata_source: dict[str, Any] = {}

            if "file" in files:
                f = files["file"]
                file_content = await f.read()
                filename = f.filename or "upload.png"
                metadata_source = dict(form.items())
            else:
                data = await request.json() or {}
                b64 = data.get("base64", "")
                if not b64:
                    return json_response({"success": False, "error": "没有上传文件"})
                file_content = self._decode_base64_payload(b64)
                if file_content is None:
                    return json_response({"success": False, "error": "图片数据无效"})
                filename = data.get("filename", "upload.png")
                metadata_source = data

            ext = Path(filename).suffix.lower()
            if not self._is_allowed_ext(ext):
                return json_response({"success": False, "error": f"不支持的文件类型: {ext}"})
            if not file_content:
                return json_response({"success": False, "error": "文件内容为空"})

            metadata = self._parse_upload_metadata(metadata_source)
            image = await self._persist_image(
                file_content=file_content,
                file_ext=ext,
                category=metadata["category"],
                tags=metadata["tags"],
                desc=metadata["desc"],
                scenes=metadata["scenes"],
                overlay_text=metadata.get("overlay_text", ""),
                emotions=metadata.get("emotions") or [],
                character=metadata.get("character", ""),
                work=metadata.get("work", ""),
                scope_mode=metadata["scope_mode"],
                origin_target=metadata["origin_target"],
            )
            if not self._db:
                logger.warning("[PluginAPI] DB 不可用，无法上传图片")
                return json_response({"success": False, "error": "db_service unavailable"}, status_code=503)
            return json_response({"success": True, "image": image, "hash": image["hash"]})
        except Exception as e:
            logger.error(f"上传图片失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_update_image(self):
        try:
            data = await request.json() or {}
            img_hash = data.get("hash")
            if not img_hash:
                return json_response({"success": False, "error": "缺少 hash"})

            new_cat = str(data.get("category") or "").strip()
            new_tags = data.get("tags")
            new_desc = data.get("desc")
            new_scenes = data.get("scenes", data.get("scene"))
            new_overlay = data.get("overlay_text")
            new_emotions = data.get("emotions")
            new_character = data.get("character") if "character" in data else None
            new_work = data.get("work") if "work" in data else None
            new_scope = self._norm_scope(data.get("scope_mode"))
            new_favorite = data.get("is_favorite")
            found = self._find_index_entry_by_hash(str(img_hash))
            if not found:
                return json_response({"success": False, "error": "Image not found"})
            target, meta = found

            updates: dict[str, Any] = {}
            if new_tags is not None:
                updates["tags"] = self._split_csv(new_tags)
            if new_desc is not None:
                updates["desc"] = new_desc
            if new_scenes is not None:
                updates["scenes"] = self._split_scenes(new_scenes)
            if new_overlay is not None:
                updates["overlay_text"] = str(new_overlay or "").strip()
            if new_emotions is not None:
                updates["emotions"] = normalize_label_list(new_emotions, csv_only=True)
            if new_character is not None:
                updates["character"] = self._normalize_character_key(str(new_character or ""))
            if new_work is not None:
                updates["work"] = self._normalize_work(new_work)
            if new_scope:
                if new_scope == "local" and not str(meta.get("origin_target", "")).strip():
                    return json_response({"success": False, "error": "Origin target missing"})
                updates["scope_mode"] = new_scope
            if new_favorite is not None:
                updates["is_favorite"] = 1 if new_favorite else 0

            if new_cat and new_cat != meta.get("category"):
                # 单张编辑也可能和批量任务并发。移动前重新按 hash 定位，
                # 并和所有 categories/ 移动入口共用同一把锁。
                async with self._category_move_lock:
                    self._validate_emotion_labels([new_cat, *updates.get("emotions", [])])
                    found = self._find_index_entry_by_hash(str(img_hash))
                    if not found:
                        return json_response({"success": False, "error": "Image not found"})
                    target, meta = found
                    if new_cat and new_cat != meta.get("category"):
                        if (
                            new_scope == "local"
                            and not str(meta.get("origin_target", "")).strip()
                        ):
                            return json_response(
                                {"success": False, "error": "Origin target missing"}
                            )
                        old_path = Path(target)
                        if not old_path.exists():
                            return json_response({"success": False, "error": "Source file not found"})
                        target_dir = self._cfg.ensure_category_dir(new_cat)
                        new_path = self._unique_path(target_dir, old_path.name)
                        await asyncio.to_thread(shutil.move, str(old_path), str(new_path))
                        moved = False
                        try:
                            moved = await self._move_index_path(
                                target, str(new_path), new_cat, updates
                            )
                        finally:
                            if not moved and new_path.exists() and not old_path.exists():
                                try:
                                    await asyncio.to_thread(
                                        shutil.move, str(new_path), str(old_path)
                                    )
                                except Exception as rollback_error:
                                    logger.error(
                                        "rollback moved image failed: "
                                        f"{new_path} -> {old_path}, {rollback_error}"
                                    )
                        if not moved:
                            return json_response({"success": False, "error": "Update index failed"})
                        await self._refresh_embedding_for_path(
                            str(new_path), old_path=target
                        )
                    elif updates:
                        if (
                            new_scope == "local"
                            and not str(meta.get("origin_target", "")).strip()
                        ):
                            return json_response(
                                {"success": False, "error": "Origin target missing"}
                            )
                        if not await self._update_index_path(target, updates):
                            return json_response(
                                {"success": False, "error": "Update index failed"}
                            )
                        if updates.keys() & {*self.REANALYZE_FIELDS, "character", "work"}:
                            await self._refresh_embedding_for_path(target)
            elif updates:
                async with self._category_move_lock:
                    self._validate_emotion_labels(updates.get("emotions", []))
                    if not await self._update_index_path(target, updates):
                        return json_response({"success": False, "error": "Update index failed"})
                if updates.keys() & {*self.REANALYZE_FIELDS, "character", "work"}:
                    await self._refresh_embedding_for_path(target)
            return json_response({"success": True})
        except Exception as e:
            logger.error(f"更新图片失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_delete_image(self):
        try:
            data = await request.json() or {}
            img_hash = (data.get("hash", "") or "").strip()
            if not img_hash:
                return json_response({"success": False, "error": "缺少 hash"})
            blacklist = data.get("blacklist", False)

            index = self._build_full_index_snapshot()
            removed: list[str] = []
            for p, m in index.items():
                if isinstance(m, dict) and m.get("hash") == img_hash:
                    removed.append(p)

            if removed:
                if blacklist and not await self._add_blacklist_hash(img_hash):
                    return json_response({"success": False, "error": "write blacklist failed"})
                deleted_paths: list[str] = []
                for target in removed:
                    try:
                        if await safe_remove_file(target):
                            deleted_paths.append(target)
                    except Exception as e:
                        logger.warning(f"删除文件失败: {e}")
                if not deleted_paths:
                    return json_response({"success": False, "error": "delete file failed"})
                await self._delete_index_paths(deleted_paths)
                if hasattr(self.plugin, "image_processor_service"):
                    self.plugin.image_processor_service.invalidate_cache(img_hash)
                return json_response({"success": True, "count": len(deleted_paths)})
            return json_response({"success": False, "error": "图片未找到"})
        except Exception as e:
            logger.error(f"删除图片失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    # ── Batch operations ──────────────────────────────────────

    async def handle_clear_images(self):
        """POST /images/clear —— 清空整个表情库（危险操作，需 {"confirm": true}）。

        只处理正式图库：删除索引引用的图片文件 + 索引条目 + 缩略图缓存，
        并让 BM25 / 语义向量索引失效。待审核池、黑名单、外部源是独立数据，
        不被"清空表情库"连带清掉。
        """
        try:
            data = await request.json() or {}
            if data.get("confirm") is not True:
                return json_response({"success": False, "error": "缺少确认标记"})

            index = self._build_full_index_snapshot()
            removed_paths: list[str] = []
            deleted_hashes: list[str] = []
            deleted = 0
            failed = 0
            for path, meta in index.items():
                if not isinstance(path, str) or not isinstance(meta, dict):
                    continue
                try:
                    exists = Path(path).resolve().is_file()
                except Exception:
                    exists = Path(path).is_file()
                if exists:
                    try:
                        ok = await safe_remove_file(path)
                    except Exception as e:
                        logger.warning(f"清空图库删除文件失败 {path}: {e}")
                        ok = False
                    if not ok:
                        # 删不掉就保留索引条目，交给存储清理重试，避免留下孤儿文件
                        failed += 1
                        continue
                    deleted += 1
                removed_paths.append(path)
                img_hash = str(meta.get("hash", "") or "")
                if img_hash:
                    deleted_hashes.append(img_hash)

            if removed_paths:
                await self._delete_index_paths(removed_paths)

            processor = getattr(self.plugin, "image_processor_service", None)
            if processor is not None and hasattr(processor, "invalidate_cache"):
                for img_hash in deleted_hashes:
                    try:
                        processor.invalidate_cache(img_hash)
                    except Exception:
                        pass

            thumbnails_removed = 0
            for thumb in self._iter_files(self._data_dir / "thumb_cache"):
                try:
                    if await safe_remove_file(str(thumb)):
                        thumbnails_removed += 1
                except Exception as e:
                    logger.debug(f"清空缩略图失败 {thumb}: {e}")

            try:
                smart = getattr(
                    getattr(self.plugin, "meme_selector", None),
                    "_smart_select_service",
                    None,
                )
                service = getattr(smart, "_embedding_service", None) if smart else None
                wipe = getattr(service, "_wipe_vector_store", None) if service else None
                if callable(wipe):
                    # 库里已经一张图都不剩，向量存储整个作废；重建成本为 0
                    await wipe()
                if smart is not None and hasattr(smart, "_invalidate_embedding_index"):
                    smart._invalidate_embedding_index()
            except Exception as e:
                logger.debug(f"清空向量库失败（不阻塞清空结果）: {e}")

            return json_response(
                {
                    "success": True,
                    "deleted": deleted,
                    "index_removed": len(removed_paths),
                    "thumbnails_removed": thumbnails_removed,
                    "failed": failed,
                }
            )
        except Exception as e:
            logger.error(f"清空表情库失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    # ── Backup export（图库备份导出）──────────────────────────

    def _backup_service_instance(self) -> BackupService:
        if self._backup_service is None:
            self._backup_service = BackupService(self.plugin)
        return self._backup_service

    @staticmethod
    def _export_task_public(task: dict) -> dict:
        return {key: value for key, value in task.items() if not key.startswith("_")}

    def _prune_export_tasks(self) -> None:
        """清理超过 TTL 的导出任务与 zip 文件，并顺手清掉无主的旧包。"""
        now = time.time()
        export_dir = self._data_dir / "exports"
        expired = [
            task_id
            for task_id, task in self.export_tasks.items()
            if str(task.get("status") or "") in self.EXPORT_TERMINAL_STATUSES
            and now - float(task.get("completed_at") or task.get("updated_at") or now)
            > self.EXPORT_TASK_TTL_SECONDS
        ]
        for task_id in expired:
            self.export_tasks.pop(task_id, None)
            self._export_task_handles.pop(task_id, None)
            try:
                (export_dir / f"{task_id}.zip").unlink(missing_ok=True)
            except OSError:
                pass
        try:
            if export_dir.is_dir():
                for path in export_dir.glob("*.zip"):
                    if path.stem in self.export_tasks:
                        continue
                    if now - path.stat().st_mtime > self.EXPORT_TASK_TTL_SECONDS:
                        path.unlink(missing_ok=True)
        except OSError:
            pass

    async def handle_export_start(self):
        """POST /images/export —— 启动备份导出任务（全库或当前筛选）。"""
        try:
            db = self._db
            if db is None:
                return json_response({"success": False, "error": "db 不可用"})
            data = await request.json() or {}
            scope = str(data.get("scope") or "all").strip().lower()
            if scope not in {"all", "filtered"}:
                scope = "all"
            include_pending = bool(data.get("include_pending", False))
            include_blacklist = bool(data.get("include_blacklist", False))
            category = str(data.get("category", "") or "")
            character = str(data.get("character", "") or "")
            work = str(data.get("work", "") or "")
            search = str(data.get("q", "") or "").lower()
            favorite_raw = data.get("favorite_only", False)
            favorite_only = (
                favorite_raw.strip().lower() == "true"
                if isinstance(favorite_raw, str)
                else bool(favorite_raw)
            )

            hashes: set[str] | None = None
            if scope == "filtered":
                getter = getattr(db, "get_emoji_hashes", None)
                if not callable(getter):
                    return json_response({"success": False, "error": "db 不支持按筛选导出"})
                hashes = set(
                    getter(
                        category=category or None,
                        search_query=search if search else None,
                        favorite_only=favorite_only,
                        character=character or None,
                        work=work or None,
                        include_secondary=True,
                    )
                )
                if not hashes:
                    return json_response({"success": False, "error": "当前筛选没有可导出的图片"})

            self._prune_export_tasks()
            task_id = uuid.uuid4().hex
            now = time.time()
            task: dict[str, Any] = {
                "task_id": task_id,
                "status": "queued",
                "phase": "collecting",
                "total": 0,
                "processed": 0,
                "library": 0,
                "pending": 0,
                "blacklist": 0,
                "missing": 0,
                "bytes": 0,
                "current_file": "",
                "error": "",
                "file_name": f"magpie-backup-{datetime.now().strftime('%Y%m%d-%H%M%S')}.zip",
                "download_url": "",
                "created_at": now,
                "updated_at": now,
            }
            self.export_tasks[task_id] = task
            handle = asyncio.create_task(
                self._run_export_task(
                    task_id,
                    hashes=hashes,
                    include_pending=include_pending,
                    include_blacklist=include_blacklist,
                    filters={
                        "scope": scope,
                        "q": search,
                        "category": category,
                        "character": character,
                        "work": work,
                        "favorite_only": favorite_only,
                        "include_pending": include_pending,
                        "include_blacklist": include_blacklist,
                    },
                ),
                name=f"meme_export_{task_id[:8]}",
            )
            self._export_task_handles[task_id] = handle
            handle.add_done_callback(
                lambda _task, value=task_id: self._export_task_handles.pop(value, None)
            )
            return json_response({"success": True, "task": self._export_task_public(task)})
        except Exception as e:
            logger.error(f"备份导出启动失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def _run_export_task(
        self,
        task_id: str,
        *,
        hashes: set[str] | None,
        include_pending: bool,
        include_blacklist: bool,
        filters: dict[str, Any],
    ) -> None:
        task = self.export_tasks.get(task_id)
        if task is None:
            return
        task.update({"status": "running", "phase": "collecting", "updated_at": time.time()})
        try:
            service = self._backup_service_instance()
            payload = await asyncio.to_thread(
                service.collect,
                hashes=hashes,
                include_pending=include_pending,
                include_blacklist=include_blacklist,
            )
            total = len(payload["library"]) + len(payload["pending"])
            task.update({"total": total, "phase": "packing", "updated_at": time.time()})
            dest = self._data_dir / "exports" / f"{task_id}.zip"

            def progress(processed: int, current: str) -> None:
                task["processed"] = processed
                task["current_file"] = current
                task["updated_at"] = time.time()

            stats = await asyncio.to_thread(
                service.write_zip,
                dest,
                payload,
                plugin_version=service.plugin_version(),
                filters=filters,
                progress=progress,
            )
            task.update(
                {
                    "status": "completed",
                    "phase": "done",
                    "processed": total,
                    "library": int(stats.get("library") or 0),
                    "pending": int(stats.get("pending") or 0),
                    "blacklist": int(stats.get("blacklist") or 0),
                    "missing": int(stats.get("missing") or 0)
                    + int(payload.get("missing") or 0),
                    "bytes": int(stats.get("bytes") or 0),
                    "current_file": "",
                    "download_url": f"/{PLUGIN_NAME}/images/export/download?task_id={task_id}",
                    "completed_at": time.time(),
                    "updated_at": time.time(),
                }
            )
        except Exception as e:
            logger.error(f"备份导出失败: {e}", exc_info=True)
            task.update(
                {
                    "status": "failed",
                    "phase": "done",
                    "error": str(e),
                    "completed_at": time.time(),
                    "updated_at": time.time(),
                }
            )

    async def handle_export_status(self):
        """GET /images/export/status —— 导出任务进度。"""
        try:
            self._prune_export_tasks()
            task_id = str(request.query.get("task_id", "") or "").strip()
            task = self.export_tasks.get(task_id)
            if task is None:
                return json_response({"success": False, "error": "任务不存在或已过期"})
            return json_response({"success": True, "task": self._export_task_public(task)})
        except Exception as e:
            logger.error(f"备份导出状态查询失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_export_download(self):
        """GET /images/export/download —— 下载完成后备份包。"""
        try:
            task_id = str(request.query.get("task_id", "") or "").strip()
            task = self.export_tasks.get(task_id)
            path = self._data_dir / "exports" / f"{task_id}.zip"
            if (
                not task_id
                or task is None
                or task.get("status") != "completed"
                or not path.is_file()
            ):
                return json_response({"success": False, "error": "备份文件不存在或已过期"}, status_code=404)
            return file_response(
                path,
                content_type="application/zip",
                filename=str(task.get("file_name") or f"{task_id}.zip"),
            )
        except Exception as e:
            logger.error(f"备份下载失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_batch_delete(self):
        try:
            data = await request.json() or {}
            hashes = set(data.get("hashes", []))
            if not hashes:
                return json_response({"success": True, "count": 0})
            index = self._build_full_index_snapshot()
            removed_paths = [
                p for p, m in index.items() if isinstance(m, dict) and m.get("hash") in hashes
            ]
            deleted_paths: list[str] = []
            for p in removed_paths:
                try:
                    if await safe_remove_file(p):
                        deleted_paths.append(p)
                except Exception as e:
                    logger.warning(f"删除文件失败 {p}: {e}")
            if deleted_paths:
                await self._delete_index_paths(deleted_paths)
            return json_response({"success": True, "count": len(deleted_paths)})
        except Exception as e:
            logger.error(f"批量删除失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_batch_move(self):
        try:
            data = await request.json() or {}
            hashes = set(data.get("hashes", []))
            target_cat = data.get("category")
            if not hashes or not target_cat:
                return json_response({"success": False, "error": "缺少参数"})
            moved_count = 0

            target_dir = self._cfg.ensure_category_dir(target_cat)
            index = self._build_full_index_snapshot()
            for p, m in list(index.items()):
                if not isinstance(m, dict) or m.get("hash") not in hashes:
                    continue
                if m.get("category") == target_cat:
                    continue
                old = Path(p)
                if not old.exists():
                    continue
                # 批量手动移动与批量重识别可能同时跑。每个文件单独持锁：
                # _unique_path() 和 move() 不会交错，向量重建又不必阻塞别的图片。
                async with self._category_move_lock:
                    if not old.exists():
                        continue
                    new = self._unique_path(target_dir, old.name)
                    await asyncio.to_thread(shutil.move, str(old), str(new))
                    moved = False
                    try:
                        moved = await self._move_index_path(p, str(new), target_cat)
                    finally:
                        if not moved and new.exists() and not old.exists():
                            try:
                                await asyncio.to_thread(shutil.move, str(new), str(old))
                            except Exception as rollback_error:
                                logger.error(
                                    f"rollback batch move failed: {new} -> {old}, {rollback_error}"
                                )
                if moved:
                    moved_count += 1
                    await self._refresh_embedding_for_path(str(new), old_path=p)
            return json_response({"success": True, "count": moved_count})
        except Exception as e:
            logger.error(f"批量移动失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_batch_character(self):
        try:
            data = await request.json() or {}
            hashes = set(data.get("hashes", []))
            character = self._normalize_character_key(str(data.get("character", "") or ""))
            if not hashes:
                return json_response({"success": False, "error": "缺少 hashes"})
            if character and character not in set(self._cfg.get_characters()):
                return json_response({"success": False, "error": f"角色无效: {character}"})
            updated = 0
            index = self._build_full_index_snapshot()
            for path, meta in index.items():
                if not isinstance(meta, dict) or meta.get("hash") not in hashes:
                    continue
                if str(meta.get("character", "") or "") == character:
                    continue
                if await self._update_index_path(path, {"character": character}):
                    await self._refresh_embedding_for_path(path)
                    updated += 1
            return json_response({"success": True, "count": updated})
        except Exception as e:
            logger.error(f"批量分配角色失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_batch_work(self):
        """批量设置/清空所选表情包的作品名（自由文本，空串表示清空标注）。"""
        try:
            data = await request.json() or {}
            hashes = set(data.get("hashes", []))
            work = self._normalize_work(data.get("work", ""))
            if not hashes:
                return json_response({"success": False, "error": "缺少 hashes"})
            updated = 0
            index = self._build_full_index_snapshot()
            for path, meta in index.items():
                if not isinstance(meta, dict) or meta.get("hash") not in hashes:
                    continue
                if str(meta.get("work", "") or "") == work:
                    continue
                if await self._update_index_path(path, {"work": work}):
                    await self._refresh_embedding_for_path(path)
                    updated += 1
            return json_response({"success": True, "count": updated})
        except Exception as e:
            logger.error(f"批量设置作品名失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_batch_scope(self):
        try:
            data = await request.json() or {}
            hashes = set(data.get("hashes", []))
            scope = self._norm_scope(data.get("scope_mode"))
            if not hashes or not scope:
                return json_response({"success": False, "error": "缺少参数"})
            updated = 0
            skipped = 0

            index = self._build_full_index_snapshot()
            for p, m in index.items():
                if not isinstance(m, dict) or m.get("hash") not in hashes:
                    continue
                if scope == "local" and not str(m.get("origin_target", "")).strip():
                    skipped += 1
                    continue
                if await self._update_index_path(p, {"scope_mode": scope}):
                    updated += 1
            return json_response({"success": True, "count": updated, "skipped": skipped})
        except Exception as e:
            logger.error(f"批量作用域更新失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_batch_favorite(self):
        try:
            data = await request.json() or {}
            hashes = set(data.get("hashes", []))
            favorite = str(data.get("favorite", "true")).lower() != "false"
            if not hashes:
                return json_response({"success": True, "count": 0})
            updated = 0

            index = self._build_full_index_snapshot()
            for p, m in index.items():
                if not isinstance(m, dict) or m.get("hash") not in hashes:
                    continue
                if await self._update_index_path(p, {"is_favorite": 1 if favorite else 0}):
                    updated += 1
            return json_response({"success": True, "count": updated})
        except Exception as e:
            logger.error(f"批量收藏失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_batch_upload(self):
        try:
            self._prune_batch_upload_tasks()
            files_data = []
            data = None
            if not (request.content_type or "").lower().startswith("multipart/"):
                data = await request.json()
            if isinstance(data, dict) and "_files" in data:
                for fi in data.get("_files", []):
                    b64 = fi.get("base64", "")
                    content = self._decode_base64_payload(b64)
                    ext = Path(fi.get("name", "upload.png")).suffix.lower()
                    if not self._is_allowed_ext(ext):
                        continue
                    if content:
                        files_data.append(
                            {
                                "filename": fi.get("name", "upload.png"),
                                "content": content,
                                "hash": self._cache.compute_hash(content),
                                "ext": ext,
                            }
                        )
                category = str(data.get("category", "")).strip()
                auto_analyze = str(data.get("auto_analyze", "false")).lower() == "true"
                character = self._normalize_character_key(str(data.get("character", "") or ""))
                work = self._normalize_work(data.get("work", ""))
                concurrency = self._optional_int(data.get("concurrency"))
                rpm = self._optional_int(data.get("rpm"))
            else:
                files = await request.files()
                form = await request.form()
                category = form.get("category", "").strip()
                auto_analyze = form.get("auto_analyze", "false").lower() == "true"
                character = self._normalize_character_key(str(form.get("character", "") or ""))
                work = self._normalize_work(form.get("work", ""))
                concurrency = self._optional_int(form.get("concurrency"))
                rpm = self._optional_int(form.get("rpm"))
                # AstrBot's PluginMultiDict keeps duplicate keys, including repeated "file".
                for f in (item for key in files.keys() for item in files.getlist(key)):
                    ext = Path(f.filename or "upload.png").suffix.lower()
                    if not self._is_allowed_ext(ext):
                        continue
                    content = await f.read()
                    if content:
                        files_data.append(
                            {
                                "filename": f.filename or "upload.png",
                                "content": content,
                                "hash": self._cache.compute_hash(content),
                                "ext": ext,
                            }
                        )

            if not files_data:
                return json_response({"success": False, "error": "没有上传有效的图片文件"})

            fallback = category or (
                self._get_category_keys()[0] if self._get_category_keys() else None
            )
            if not fallback:
                return json_response({"success": False, "error": "未配置任何分类"})

            task_id = str(uuid.uuid4())
            now = self._task_now()
            self.batch_upload_tasks[task_id] = {
                "kind": "upload",
                "status": "queued",
                "total": len(files_data),
                "processed": 0,
                "success": 0,
                "failed": 0,
                "analyzed": 0,
                "results": [],
                "current_file": "",
                "phase": "",
                "paused": False,
                "cancel_requested": False,
                "auto_analyze": bool(auto_analyze),
                "created_at": now,
                "started_at": 0.0,
                "updated_at": now,
            }
            asyncio.create_task(
                self._process_batch(
                    task_id,
                    files_data,
                    category,
                    auto_analyze,
                    fallback,
                    character,
                    work,
                    concurrency=concurrency,
                    rpm=rpm,
                )
            )
            defaults = self._batch_throttle_defaults()
            return json_response(
                {
                    "success": True,
                    "task_id": task_id,
                    "total": len(files_data),
                    "concurrency": (
                        concurrency if concurrency is not None else defaults["concurrency"]
                    ),
                    "rpm": rpm if rpm is not None else defaults["rpm"],
                }
            )
        except Exception as e:
            logger.error(f"批量上传失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def _process_batch(
        self,
        task_id: str,
        files_data: list[dict],
        category: str,
        auto_analyze: bool,
        fallback: str,
        character: str = "",
        work: str = "",
        *,
        concurrency: int | None = None,
        rpm: int | None = None,
    ) -> None:
        """批量导入的后台执行体。

        自动识别开启时用 worker pool + 限流器并发跑 VLM：并发数与 RPM 由配置
        决定，遇到 429 / 5xx / 超时会退避重试，避免几百张图直接把上游打挂。
        关闭自动识别时纯落盘，串行即可（瓶颈在磁盘和 DB 写锁）。
        """
        task = self.batch_upload_tasks.get(task_id)
        if not task:
            return
        try:
            if not self._db:
                self._finish_batch_task(task, status="failed", error="db_service unavailable")
                return

            throttle = build_analysis_throttle(
                self._cfg,
                name=f"batch:{task_id[:8]}",
                concurrency=concurrency,
                rpm=rpm,
            )
            workers_count = throttle.concurrency if auto_analyze else 1
            task["status"] = "processing"
            task["started_at"] = self._task_now()
            task["concurrency"] = workers_count
            task["rpm"] = throttle.rpm if auto_analyze else 0
            task["auto_analyze"] = bool(auto_analyze)
            task["updated_at"] = task["started_at"]

            async def handle(file_data: dict) -> None:
                await self._process_batch_item(
                    task,
                    file_data,
                    category=category,
                    auto_analyze=auto_analyze,
                    fallback=fallback,
                    character=character,
                    work=work,
                    throttle=throttle,
                )

            await self._run_batch_workers(task, files_data, handle, workers=workers_count)

            task["throttle"] = throttle.snapshot()
            if task.get("cancel_requested"):
                self._finish_batch_task(task, status="cancelled")
            else:
                self._finish_batch_task(task, status="completed")
        except asyncio.CancelledError:
            self._finish_batch_task(task, status="cancelled")
            raise
        except Exception as e:
            logger.error(f"批量上传任务 {task_id} 失败: {e}", exc_info=True)
            self._finish_batch_task(task, status="failed", error=str(e))

    def _finish_batch_task(self, task: dict, *, status: str, error: str = "") -> None:
        task["status"] = status
        if error:
            task["error"] = error
        task["current_file"] = ""
        task["completed_at"] = self._task_now()
        task["updated_at"] = task["completed_at"]

    async def _await_batch_resume(self, task: dict) -> bool:
        """暂停时挂起当前 worker；返回 False 表示任务已被取消。"""
        was_paused = False
        while task.get("paused") and not task.get("cancel_requested"):
            was_paused = True
            task["status"] = "paused"
            task["updated_at"] = self._task_now()
            await asyncio.sleep(self.BATCH_PAUSE_POLL_SECONDS)
        if task.get("cancel_requested"):
            return False
        if was_paused or task.get("status") == "paused":
            task["status"] = "processing"
        return True

    async def _run_batch_workers(
        self,
        task: dict,
        items: list[dict],
        handler,
        *,
        workers: int,
    ) -> None:
        """用固定数量的 worker 消费一份待办列表，供批量导入 / 批量重新识别共用。

        游标加锁保证每个条目只被取走一次；每轮取件前先过一次暂停 / 取消检查，
        这样点了暂停之后不会再有新的上游请求发出。
        """
        cursor = 0
        pick_lock = asyncio.Lock()

        async def take_next() -> dict | None:
            nonlocal cursor
            async with pick_lock:
                if cursor >= len(items):
                    return None
                item = items[cursor]
                cursor += 1
                return item

        async def worker() -> None:
            while True:
                if not await self._await_batch_resume(task):
                    return
                item = await take_next()
                if item is None:
                    return
                await handler(item)

        await asyncio.gather(*(worker() for _ in range(max(1, int(workers)))))

    async def _analyze_batch_item(
        self, file_data: dict, throttle, known: dict[str, str] | None = None
    ) -> dict | None:
        """对单张图跑一次视觉分类；失败或被判定为非表情包时返回 None。

        known 是调用方已确认的作品 / 角色，会写进提示词让模型直接采用。
        """
        proc = self.plugin.image_processor_service
        if not proc:
            return None
        tmp = self._data_dir / "temp" / f"{file_data['hash']}{file_data['ext']}"
        try:
            await asyncio.to_thread(tmp.parent.mkdir, parents=True, exist_ok=True)
            await asyncio.to_thread(tmp.write_bytes, file_data["content"])
            classified = await throttle.run(
                proc.classify_image,
                event=None,
                file_path=str(tmp),
                categories=list(self._cfg.categories or []),
                content_filtration=False,
                known=known or None,
            )
        except Exception as e:
            logger.warning(f"[PluginAPI] 批量自动识别失败（{file_data['filename']}）: {e}")
            return None
        finally:
            try:
                await asyncio.to_thread(tmp.unlink, True)
            except Exception as cleanup_error:
                logger.debug(f"[PluginAPI] 清理临时文件失败 {tmp}: {cleanup_error}")
        return self._normalize_analysis_result(classified, proc)

    @staticmethod
    def _normalize_analysis_result(classified, proc) -> dict | None:
        """把 classify_image 的 7 元组整理成字段字典；结果不可用时返回 None。"""
        try:
            raw_cat, raw_tags, raw_desc, _emotion, raw_scenes, overlay_text, emotions = classified
        except (TypeError, ValueError):
            logger.warning("[PluginAPI] 视觉模型返回格式异常，跳过自动标注")
            return None
        rejected = {
            getattr(proc, "CATEGORY_FILTERED", "过滤不通过"),
            getattr(proc, "CATEGORY_NOT_EMOJI", "非表情包"),
        }
        # 分类无效时整份分析结果都不采用：上游插件这里只回退了分类，却留下了
        # 同一次分析产生的标签 / 图上文字，等于把废弃结果写进库。
        if not raw_cat or raw_cat in rejected:
            return None
        return {
            "category": raw_cat,
            "tags": list(raw_tags or []),
            "desc": str(raw_desc or ""),
            "scenes": list(raw_scenes or []),
            "overlay_text": str(overlay_text or ""),
            "emotions": list(emotions or []),
        }

    async def _analyze_existing_image(
        self, path: str, throttle, known: dict[str, str] | None = None
    ) -> dict | None:
        """对已入库的图片原地跑一次视觉分类，不复制文件、不写临时文件。

        known 只放作品 / 角色：overlay_text、tags、desc 正是本次要刷新的字段，
        把旧值回喂给模型会形成自我强化，越刷越偏。
        """
        proc = getattr(self.plugin, "image_processor_service", None)
        if not proc:
            return None
        try:
            classified = await throttle.run(
                proc.classify_image,
                event=None,
                file_path=str(path),
                categories=list(self._cfg.categories or []),
                content_filtration=False,
                known=known or None,
            )
        except Exception as e:
            logger.warning(f"[PluginAPI] 重新识别失败（{path}）: {e}")
            return None
        return self._normalize_analysis_result(classified, proc)

    async def _process_batch_item(
        self,
        task: dict,
        file_data: dict,
        *,
        category: str,
        auto_analyze: bool,
        fallback: str,
        character: str,
        work: str,
        throttle,
    ) -> None:
        """处理批量导入中的单张图片，并把结果写回任务进度。"""
        analyzed = False
        task["current_file"] = file_data["filename"]
        try:
            fields = {
                "category": category or fallback,
                "tags": [],
                "desc": "",
                "scenes": [],
                "overlay_text": "",
                "emotions": [],
            }
            if auto_analyze:
                task["phase"] = "analyzing"
                analysis = await self._analyze_batch_item(
                    file_data, throttle, self._known_facts(work=work, character=character)
                )
                if analysis:
                    analyzed = True
                    # 用户显式指定分类时以用户为准，其余语义字段仍采用识别结果。
                    if not category:
                        fields["category"] = analysis["category"]
                    fields.update(
                        {k: v for k, v in analysis.items() if k != "category"}
                    )
            task["phase"] = "storing"
            image = await self._persist_image(
                file_content=file_data["content"],
                file_ext=file_data["ext"],
                category=fields["category"],
                file_hash=file_data["hash"],
                tags=fields["tags"],
                desc=fields["desc"],
                scenes=fields["scenes"],
                overlay_text=fields["overlay_text"],
                emotions=fields["emotions"],
                character=character,
                work=work,
            )
            self._append_batch_result(
                task,
                {
                    "hash": image["hash"],
                    "category": image["category"],
                    "filename": file_data["filename"],
                    "analyzed": analyzed,
                    "success": True,
                },
            )
            task["success"] += 1
            if analyzed:
                task["analyzed"] = int(task.get("analyzed", 0)) + 1
        except Exception as e:
            logger.error(f"处理文件 {file_data['filename']} 失败: {e}")
            self._append_batch_result(
                task,
                {"filename": file_data["filename"], "success": False, "error": str(e)},
            )
            task["failed"] += 1
        finally:
            task["processed"] += 1
            task["updated_at"] = self._task_now()
            task["throttle"] = throttle.snapshot()

    # ── Batch re-analyze（对已入库表情重跑视觉识别）────────────

    @staticmethod
    def _needs_reanalysis(meta: dict) -> bool:
        """判断条目是否缺少语义标注：没有标签或没有描述就算缺。

        从旧插件迁移过来、或者关掉自动识别批量导入进来的表情，通常就是这一类。
        """
        return not (meta.get("tags") or []) or not str(meta.get("desc") or "").strip()

    @staticmethod
    def _missing_description(meta: dict) -> bool:
        """判断条目是不是「识别失败」：描述为空。

        WebUI 列表里这类条目显示成「暂无描述」。描述是语义检索的主要依据，
        描述空着基本等于这张图搜不出来，所以单独拎出来一档，方便集中补。
        """
        return not str(meta.get("desc") or "").strip()

    def _semantic_reanalyze_hashes(self, filters) -> set[str]:
        """Use the library's filters for both the preview count and the task."""
        return set(self._db.get_emoji_hashes(
            category=str(filters.get("category") or "") or None,
            search_query=str(filters.get("q") or "").lower() or None,
            favorite_only=str(filters.get("favorite_only") or "").lower() == "true",
            character=str(filters.get("character") or "") or None,
            work=str(filters.get("work") or "") or None,
            include_secondary=True,
        ))

    @classmethod
    def _needs_semantics(cls, meta: dict) -> bool:
        return cls._missing_description(meta) or not (meta.get("tags") or meta.get("scenes"))

    def _collect_reanalyze_targets(
        self,
        *,
        target: str,
        hashes: list[str],
        limit: int | None,
        scope: str = "library",
        ids: list[Any] | None = None,
        filters: dict | None = None,
    ) -> tuple[list[dict], str]:
        """按目标范围挑出要重跑识别的条目，返回 (待办列表, 错误信息)。

        selected 用前端勾选的 hash（与其他批量接口一致），missing 只挑缺标注
        的，all 是全库。非 selected 模式按入库时间正序排，便于先补最老的一批。

        scope="pending" 时改为在待审核池里挑，selected 用 pending id。
        """
        if scope == "pending":
            if target == "semantics":
                return [], "当前筛选补语义仅用于正式图库"
            return self._collect_pending_reanalyze_targets(
                target=target, ids=ids or [], limit=limit
            )
        index = self._build_full_index_snapshot()
        if not index:
            return [], "索引为空，没有可重新识别的表情包"

        picked: list[tuple[str, dict]] = []
        if target == "selected":
            wanted = {str(h).strip() for h in hashes if str(h or "").strip()}
            if not wanted:
                return [], "没有选择任何表情包"
            for path, meta in index.items():
                if isinstance(meta, dict) and str(meta.get("hash", "")) in wanted:
                    picked.append((path, meta))
        else:
            semantic_hashes = (
                self._semantic_reanalyze_hashes(filters or {}) if target == "semantics" else None
            )
            for path, meta in index.items():
                if not isinstance(meta, dict):
                    continue
                if target == "missing" and not self._needs_reanalysis(meta):
                    continue
                if target == "no_desc" and not self._missing_description(meta):
                    continue
                if semantic_hashes is not None and (
                    meta.get("hash") not in semantic_hashes or not self._needs_semantics(meta)
                ):
                    continue
                picked.append((path, meta))
            picked.sort(key=lambda kv: str(kv[1].get("created_at", "")))

        if limit and limit > 0:
            picked = picked[:limit]
        picked = picked[: self.REANALYZE_MAX_ITEMS]
        if not picked:
            return [], "没有符合条件的表情包"
        return [
            {
                "kind": "library",
                "path": path,
                "filename": str(meta.get("original_name") or Path(path).name),
                "meta": dict(meta),
            }
            for path, meta in picked
        ], ""

    def _collect_pending_reanalyze_targets(
        self, *, target: str, ids: list[Any], limit: int | None
    ) -> tuple[list[dict], str]:
        """待审核池的重新识别待办；selected 用前端勾选的 pending id。"""
        db = self._db
        if not db or not hasattr(db, "get_pending_paginated"):
            return [], "db 不可用"
        rows, _total, _counts = db.get_pending_paginated(
            page=1, page_size=self.REANALYZE_MAX_ITEMS
        )

        wanted: set[int] = set()
        for raw in ids or []:
            value = self._optional_int(raw)
            if value:
                wanted.add(value)
        if target == "selected" and not wanted:
            return [], "没有选择任何待审核图片"

        picked: list[dict] = []
        for row in rows or []:
            if not isinstance(row, dict):
                continue
            row_id = self._optional_int(row.get("id")) or 0
            path = str(row.get("path", "") or "")
            if not row_id or not path:
                continue
            if target == "selected":
                if row_id not in wanted:
                    continue
            elif target == "missing" and not self._needs_reanalysis(row):
                continue
            elif target == "no_desc" and not self._missing_description(row):
                continue
            picked.append(
                {
                    "kind": "pending",
                    "pending_id": row_id,
                    "path": path,
                    "filename": str(row.get("original_name") or Path(path).name),
                    "meta": dict(row),
                }
            )
        if target != "selected":
            picked.sort(
                key=lambda item: self._optional_int(item["meta"].get("created_at")) or 0
            )
        if limit and limit > 0:
            picked = picked[:limit]
        picked = picked[: self.REANALYZE_MAX_ITEMS]
        if not picked:
            return [], "没有符合条件的待审核图片"
        return picked, ""

    async def handle_reanalyze_scan(self):
        """统计可重新识别的条目数量，供 WebUI 在开跑前显示预估。"""
        try:
            index = self._build_full_index_snapshot()
            total = 0
            missing = 0
            no_desc = 0
            for meta in index.values():
                if not isinstance(meta, dict):
                    continue
                total += 1
                if self._needs_reanalysis(meta):
                    missing += 1
                if self._missing_description(meta):
                    no_desc += 1
            pending_total = 0
            pending_missing = 0
            pending_no_desc = 0
            db = self._db
            if db and hasattr(db, "get_pending_paginated"):
                try:
                    rows, pending_total, _counts = db.get_pending_paginated(
                        page=1, page_size=self.REANALYZE_MAX_ITEMS
                    )
                    valid_rows = [row for row in rows or [] if isinstance(row, dict)]
                    pending_missing = sum(
                        1 for row in valid_rows if self._needs_reanalysis(row)
                    )
                    pending_no_desc = sum(
                        1 for row in valid_rows if self._missing_description(row)
                    )
                except Exception as scan_error:
                    logger.debug(f"[PluginAPI] 统计待审核重识别范围失败: {scan_error}")
            payload = {
                "success": True,
                "total": total,
                "missing": missing,
                "no_desc": no_desc,
                "pending_total": int(pending_total or 0),
                "pending_missing": pending_missing,
                "pending_no_desc": pending_no_desc,
            }
            if request.query.get("include_semantics") == "true" and hasattr(db, "get_emoji_hashes"):
                eligible = self._semantic_reanalyze_hashes(request.query)
                payload["semantics"] = sum(
                    1 for meta in index.values()
                    if isinstance(meta, dict) and meta.get("hash") in eligible
                    and self._needs_semantics(meta)
                )
            payload.update(self._batch_throttle_defaults())
            payload["max_items"] = self.REANALYZE_MAX_ITEMS
            return json_response(payload)
        except Exception as e:
            logger.error(f"扫描重新识别范围失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_missing_description(self):
        """GET /images/missing-description —— 列出识别失败（描述为空）的条目。

        scope=library 查已入库表情库，scope=pending 查待审核池。WebUI 的「识别失败
        检测」先用它把清单摆出来，再让用户决定逐张手写还是交给批量重跑。
        """
        try:
            scope = str(request.query.get("scope", "library") or "library").strip().lower()
            if scope not in self.REANALYZE_SCOPES:
                scope = "library"
            page = max(1, request.query.get("page", 1, type=int) or 1)
            page_size = max(1, min(request.query.get("size", 24, type=int) or 24, 200))

            items: list[dict[str, Any]] = []
            scanned = 0
            truncated = False
            if scope == "pending":
                db = self._db
                if db and hasattr(db, "get_pending_paginated"):
                    rows, pending_total, _counts = db.get_pending_paginated(
                        page=1, page_size=self.REANALYZE_MAX_ITEMS
                    )
                    scanned = int(pending_total or 0)
                    truncated = scanned > self.REANALYZE_MAX_ITEMS
                    for row in rows or []:
                        if not isinstance(row, dict) or not self._missing_description(row):
                            continue
                        item = self._build_pending_item(row)
                        if item:
                            items.append(item)
                    items.sort(key=lambda it: self._optional_int(it.get("created_at")) or 0)
            else:
                for path_str, meta in self._build_full_index_snapshot().items():
                    if not isinstance(meta, dict):
                        continue
                    scanned += 1
                    if not self._missing_description(meta):
                        continue
                    item = self._build_image_item(path_str, meta)
                    if item:
                        items.append(item)
                # 老的先补：入库时间正序，和批量重新识别的处理顺序保持一致
                items.sort(
                    key=lambda it: (
                        self._optional_int(it.get("created_at")) or 0,
                        str(it.get("hash", "")),
                    )
                )

            total = len(items)
            start = (page - 1) * page_size
            return json_response(
                {
                    "success": True,
                    "scope": scope,
                    "page": page,
                    "size": page_size,
                    "total": total,
                    "scanned": scanned,
                    "truncated": truncated,
                    # 前端用它把「只检查了最新 N 条」说清楚，别让人以为清单就是全部
                    "max_items": self.REANALYZE_MAX_ITEMS,
                    "images": items[start : start + page_size],
                }
            )
        except Exception as e:
            logger.error(f"列出识别失败条目失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_batch_reanalyze(self):
        """启动一个批量重新识别任务，补齐或覆盖标签 / 描述 / 场景 / 图上文字 / 情绪。

        正式库默认不改分类，只把识别结果作为建议列出；auto_category=True 时才
        会应用分类并移动文件。待审核池的分类仍是数据库字段，按原有逻辑修正。
        """
        try:
            self._prune_batch_upload_tasks()
            if not self._db:
                return json_response({"success": False, "error": "db_service unavailable"})
            if not getattr(self.plugin, "image_processor_service", None):
                return json_response({"success": False, "error": "视觉识别服务不可用"})

            data = await request.json() or {}
            target = str(data.get("target", "selected") or "selected").strip().lower()
            if target not in self.REANALYZE_TARGETS:
                return json_response({"success": False, "error": f"未知的目标范围: {target}"})
            scope = str(data.get("scope", "library") or "library").strip().lower()
            if scope not in self.REANALYZE_SCOPES:
                return json_response({"success": False, "error": f"未知的作用范围: {scope}"})
            hashes = [str(h) for h in (data.get("hashes") or []) if str(h or "").strip()]
            items, error = self._collect_reanalyze_targets(
                target=target,
                hashes=hashes,
                limit=self._optional_int(data.get("limit")),
                scope=scope,
                ids=list(data.get("ids") or []),
                filters=data.get("filters") if isinstance(data.get("filters"), dict) else None,
            )
            if error:
                return json_response({"success": False, "error": error})

            can_replace = target != "semantics"
            overwrite = can_replace and bool(data.get("overwrite"))
            auto_category = can_replace and scope == "library" and bool(data.get("auto_category"))
            concurrency = self._optional_int(data.get("concurrency"))
            rpm = self._optional_int(data.get("rpm"))

            task_id = str(uuid.uuid4())
            now = self._task_now()
            self.batch_upload_tasks[task_id] = {
                "kind": "reanalyze",
                "scope": scope,
                "status": "queued",
                "total": len(items),
                "processed": 0,
                "success": 0,
                "failed": 0,
                "analyzed": 0,
                "results": [],
                "current_file": "",
                "phase": "",
                "paused": False,
                "cancel_requested": False,
                "auto_analyze": True,
                "auto_category": auto_category,
                "created_at": now,
                "started_at": 0.0,
                "updated_at": now,
            }
            asyncio.create_task(
                self._process_reanalyze_batch(
                    task_id,
                    items,
                    overwrite=overwrite,
                    auto_category=auto_category,
                    concurrency=concurrency,
                    rpm=rpm,
                )
            )
            defaults = self._batch_throttle_defaults()
            return json_response(
                {
                    "success": True,
                    "task_id": task_id,
                    "total": len(items),
                    "scope": scope,
                    "auto_category": auto_category,
                    "concurrency": (
                        concurrency if concurrency is not None else defaults["concurrency"]
                    ),
                    "rpm": rpm if rpm is not None else defaults["rpm"],
                }
            )
        except Exception as e:
            logger.error(f"批量重新识别启动失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def _process_reanalyze_batch(
        self,
        task_id: str,
        items: list[dict],
        *,
        overwrite: bool,
        auto_category: bool = False,
        concurrency: int | None = None,
        rpm: int | None = None,
    ) -> None:
        """批量重新识别的后台执行体，与批量导入共用限流器和进度 / 控制协议。"""
        task = self.batch_upload_tasks.get(task_id)
        if not task:
            return
        try:
            throttle = build_analysis_throttle(
                self._cfg,
                name=f"reanalyze:{task_id[:8]}",
                concurrency=concurrency,
                rpm=rpm,
            )
            task["status"] = "processing"
            task["started_at"] = self._task_now()
            task["concurrency"] = throttle.concurrency
            task["rpm"] = throttle.rpm
            task["updated_at"] = task["started_at"]

            async def handle(item: dict) -> None:
                await self._reanalyze_batch_item(
                    task,
                    item,
                    overwrite=overwrite,
                    auto_category=auto_category,
                    throttle=throttle,
                )

            await self._run_batch_workers(
                task, items, handle, workers=throttle.concurrency
            )

            task["throttle"] = throttle.snapshot()
            if task.get("cancel_requested"):
                self._finish_batch_task(task, status="cancelled")
            else:
                self._finish_batch_task(task, status="completed")
        except asyncio.CancelledError:
            self._finish_batch_task(task, status="cancelled")
            raise
        except Exception as e:
            logger.error(f"批量重新识别任务 {task_id} 失败: {e}", exc_info=True)
            self._finish_batch_task(task, status="failed", error=str(e))

    @classmethod
    def _merge_reanalysis(
        cls,
        meta: dict,
        analysis: dict,
        *,
        overwrite: bool,
        fields: tuple[str, ...] | None = None,
    ) -> dict[str, Any]:
        """把识别结果合并进现有元数据，返回真正需要写库的字段。

        overwrite=False 时只填空位，人工校对过的标注不会被模型覆盖；
        overwrite=True 时逐字段比对，值没变化的字段也不会进 updates。
        fields 可指定要合并的字段范围，默认是 REANALYZE_FIELDS。
        """
        updates: dict[str, Any] = {}
        for field in fields or cls.REANALYZE_FIELDS:
            fresh = analysis.get(field)
            if isinstance(fresh, list):
                fresh = [str(v).strip() for v in fresh if str(v or "").strip()]
            else:
                fresh = str(fresh or "").strip()
            if not fresh:
                continue
            current = meta.get(field)
            current_empty = not (
                current if isinstance(current, list) else str(current or "").strip()
            )
            if not overwrite and not current_empty:
                continue
            if isinstance(fresh, list):
                if [str(v) for v in (current or [])] == fresh:
                    continue
            elif str(current or "").strip() == fresh:
                continue
            updates[field] = fresh
        return updates

    async def _apply_library_reanalysis(
        self,
        *,
        img_hash: str,
        analysis: dict,
        overwrite: bool,
        auto_category: bool,
    ) -> dict[str, Any]:
        """把重新识别结果写回正式库，可选同步应用分类。

        批量任务开始时拿到的 path 只是快照。写回前先按 hash 重新查当前记录，
        避免图片已被手动移动后继续操作孤儿路径；分类迁移全程持锁，防止并发
        worker 同时移动同一张图或抢同一个目标文件名。
        """
        if not img_hash:
            raise RuntimeError("图片记录缺少 hash")

        async with self._category_move_lock:
            found = self._find_index_entry_by_hash(img_hash)
            if not found:
                raise RuntimeError("图片索引已不存在，跳过写入")
            current_path, current_meta = found
            updates = self._merge_reanalysis(
                current_meta, analysis, overwrite=overwrite
            )

            current_category = str(current_meta.get("category", "") or "")
            suggested_category = str(analysis.get("category", "") or "")
            category_changed = bool(
                auto_category
                and suggested_category
                and suggested_category != current_category
            )
            labels = updates.get("emotions", [])
            if category_changed:
                labels = [suggested_category, *labels]
            self._validate_emotion_labels(labels)
            final_path = current_path

            if category_changed:
                old_path = Path(current_path)
                if not await asyncio.to_thread(os.path.exists, current_path):
                    raise FileNotFoundError("图片文件已不存在")

                target_dir = self._cfg.ensure_category_dir(suggested_category)
                new_path = self._unique_path(target_dir, old_path.name)
                await asyncio.to_thread(
                    shutil.move, str(old_path), str(new_path)
                )
                moved = False
                try:
                    # 语义字段和分类在同一次 move_path 事务里落库，避免
                    # “文件已移动，但标签/描述更新失败”的中间状态。
                    moved = await self._move_index_path(
                        current_path, str(new_path), suggested_category, updates
                    )
                finally:
                    if not moved and new_path.exists() and not old_path.exists():
                        try:
                            await asyncio.to_thread(
                                shutil.move, str(new_path), str(old_path)
                            )
                        except Exception as rollback_error:
                            logger.error(
                                "回滚重新识别分类移动失败: "
                                f"{new_path} -> {old_path}, {rollback_error}"
                            )
                if not moved:
                    raise RuntimeError("移动图片索引失败")
                final_path = str(new_path)
            elif updates:
                if not await self._update_index_path(current_path, updates):
                    raise RuntimeError("写入索引失败")

        changed = set(updates)
        if category_changed:
            changed.add("category")
            # 向量刷新放在锁外：分类和索引已经安全落库，嵌入调用可能较慢，
            # 不该阻塞其他图片的文件迁移。
            await self._refresh_embedding_for_path(
                final_path, old_path=current_path
            )
        elif updates:
            await self._refresh_embedding_for_path(final_path)

        return {
            "path": final_path,
            "old_path": current_path if category_changed else "",
            "old_category": current_category,
            "new_category": (
                suggested_category if category_changed else current_category
            ),
            "category_changed": category_changed,
            "changed": sorted(changed),
            "updates": updates,
        }

    async def _reanalyze_batch_item(
        self,
        task: dict,
        item: dict,
        *,
        overwrite: bool,
        auto_category: bool,
        throttle,
    ) -> None:
        """重跑单张表情的识别，并把结果写回（表情库写索引，待审核池写 pending 行）。"""
        path = str(item.get("path", "") or "")
        meta = item.get("meta") or {}
        filename = str(item.get("filename") or Path(path).name)
        kind = str(item.get("kind") or "library")
        pending_id = int(item.get("pending_id") or 0)
        task["current_file"] = filename
        img_hash = str(meta.get("hash", "") or "")
        try:
            if kind == "library":
                # 任务可能排队很久：先按 hash 找当前路径，快照里的 path 已经过期时
                # 不能拿旧路径去读文件，更不能在旧路径上移动索引。
                found = self._find_index_entry_by_hash(img_hash) if img_hash else None
                if not found:
                    raise RuntimeError("图片索引已不存在")
                path, meta = found
            elif self._db and hasattr(self._db, "get_pending"):
                current = self._db.get_pending(pending_id)
                if not current:
                    raise RuntimeError("待审核记录已不存在")
                path = str(current.get("path", "") or "")
                meta = current
            if not path or not await asyncio.to_thread(os.path.exists, path):
                raise FileNotFoundError("图片文件已不存在")

            task["phase"] = "analyzing"
            # 已填的作品 / 角色是可信线索，喂给模型比让它重新猜准得多
            analysis = await self._analyze_existing_image(
                path,
                throttle,
                self._known_facts(work=meta.get("work"), character=meta.get("character")),
            )
            if not analysis:
                self._append_batch_result(
                    task,
                    {
                        "filename": filename,
                        "hash": img_hash,
                        "success": False,
                        "error": "识别未返回可用结果",
                    },
                )
                task["failed"] += 1
                return

            task["analyzed"] = int(task.get("analyzed", 0) or 0) + 1
            task["phase"] = "storing"
            if kind == "pending":
                # 待审核记录里的分类只是一个字段，改它不涉及移动文件，可以顺手修正。
                # 写回前重新读当前行，避免任务排队期间的人工修改被旧快照覆盖。
                async with self._category_move_lock:
                    current = (
                        self._db.get_pending(pending_id)
                        if self._db and hasattr(self._db, "get_pending")
                        else None
                    )
                    if not current:
                        raise RuntimeError("待审核记录已不存在")
                    meta = current
                    updates = self._merge_reanalysis(meta, analysis, overwrite=overwrite)
                    updates.update(
                        self._merge_reanalysis(
                            meta, analysis, overwrite=overwrite, fields=("category",)
                        )
                    )
                    labels = updates.get("emotions", [])
                    if "category" in updates:
                        labels = [updates["category"], *labels]
                    self._validate_emotion_labels(labels)
                    if updates and not await self._db.update_pending(pending_id, updates):
                        raise RuntimeError("写入待审核记录失败")
            else:
                outcome = await self._apply_library_reanalysis(
                    img_hash=img_hash,
                    analysis=analysis,
                    overwrite=overwrite,
                    auto_category=auto_category,
                )
                updates = outcome["updates"]

            suggested = str(analysis.get("category", "") or "")
            if kind == "library":
                category_changed = bool(outcome["category_changed"])
                old_category = str(outcome["old_category"] or "")
                new_category = str(outcome["new_category"] or "")
            else:
                category_changed = "category" in updates
                old_category = str(meta.get("category", "") or "")
                new_category = (
                    str(updates.get("category") or old_category)
                    if "category" in updates
                    else old_category
                )
            changed_fields = set(updates)
            if category_changed:
                changed_fields.add("category")
            self._append_batch_result(
                task,
                {
                    "filename": filename,
                    "hash": img_hash,
                    "kind": kind,
                    "pending_id": pending_id,
                    "category": new_category,
                    "old_category": old_category,
                    "new_category": new_category,
                    "category_changed": category_changed,
                    "suggested_category": (
                        ""
                        if category_changed or suggested == old_category
                        else suggested
                    ),
                    "changed": sorted(changed_fields),
                    "analyzed": True,
                    "success": True,
                },
            )
            task["success"] += 1
        except Exception as e:
            logger.warning(f"重新识别 {filename} 失败: {e}")
            self._append_batch_result(
                task,
                {
                    "filename": filename,
                    "hash": img_hash,
                    "success": False,
                    "error": str(e),
                },
            )
            task["failed"] += 1
        finally:
            task["processed"] += 1
            task["updated_at"] = self._task_now()
            task["throttle"] = throttle.snapshot()

    def _append_batch_result(self, task: dict, result: dict) -> None:
        """记录单张结果；成功条目做上限保护，失败条目全留以便排查。"""
        results = task.setdefault("results", [])
        if len(results) < self.BATCH_MAX_RESULTS_KEPT or not result.get("success"):
            results.append(result)

    @staticmethod
    def _batch_eta_seconds(task: dict) -> float | None:
        """按已完成部分的平均耗时推算剩余秒数。"""
        processed = int(task.get("processed", 0) or 0)
        total = int(task.get("total", 0) or 0)
        started_at = float(task.get("started_at") or 0)
        if processed <= 0 or total <= processed or not started_at:
            return None
        elapsed = max(0.0, float(task.get("updated_at") or started_at) - started_at)
        if elapsed <= 0:
            return None
        return round(elapsed / processed * (total - processed), 1)

    def _batch_status_payload(self, task_id: str, task: dict) -> dict:
        throttle = task.get("throttle") or {}
        return {
            "success": True,
            "task_id": task_id,
            "kind": str(task.get("kind", "upload") or "upload"),
            "status": task["status"],
            "total": task["total"],
            "processed": task["processed"],
            "success_count": task["success"],
            "failed_count": task["failed"],
            "analyzed_count": int(task.get("analyzed", 0) or 0),
            "current_file": str(task.get("current_file", "") or ""),
            "phase": str(task.get("phase", "") or ""),
            "paused": bool(task.get("paused")),
            "cancel_requested": bool(task.get("cancel_requested")),
            "auto_analyze": bool(task.get("auto_analyze")),
            "auto_category": bool(task.get("auto_category")),
            "concurrency": int(task.get("concurrency", 1) or 1),
            "rpm": int(task.get("rpm", 0) or 0),
            "rate_limited_count": int(throttle.get("rate_limited", 0) or 0),
            "retried_count": int(throttle.get("retried", 0) or 0),
            "started_at": float(task.get("started_at") or 0),
            "updated_at": float(task.get("updated_at") or 0),
            "eta_seconds": self._batch_eta_seconds(task),
            "error": task.get("error", ""),
            "results": task.get("results", []),
        }

    async def handle_batch_upload_status(self):
        self._prune_batch_upload_tasks()
        task_id = request.query.get("task_id", "").strip()
        if not task_id:
            return json_response({"success": False, "error": "无效的任务ID"})
        task = self.batch_upload_tasks.get(task_id)
        if not task:
            return json_response({"success": False, "error": "任务不存在或已过期"})
        return json_response(self._batch_status_payload(task_id, task))

    async def handle_batch_upload_control(self):
        """暂停 / 继续 / 取消一个正在跑的批量导入任务。"""
        try:
            data = await request.json() or {}
            task_id = str(data.get("task_id", "") or "").strip()
            action = str(data.get("action", "") or "").strip().lower()
            if not task_id:
                return json_response({"success": False, "error": "无效的任务ID"})
            task = self.batch_upload_tasks.get(task_id)
            if not task:
                return json_response({"success": False, "error": "任务不存在或已过期"})
            if action not in {"pause", "resume", "cancel"}:
                return json_response({"success": False, "error": f"未知操作: {action}"})
            if task.get("status") not in self.BATCH_ACTIVE_STATUSES:
                return json_response({"success": False, "error": "任务已结束"})

            if action == "pause":
                task["paused"] = True
                task["status"] = "paused"
            elif action == "resume":
                task["paused"] = False
                task["status"] = "processing"
            else:
                task["cancel_requested"] = True
                task["paused"] = False
            task["updated_at"] = self._task_now()
            return json_response(self._batch_status_payload(task_id, task))
        except Exception as e:
            logger.error(f"批量导入控制失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    # ── Repair / Storage maintenance ─────────────────────────

    async def handle_scope_repair(self):
        try:
            data = await request.json() or {}
            origin_target = str(data.get("origin_target", "") or "").strip()
            if not origin_target:
                return json_response({"success": False, "error": "缺少 origin_target"})

            hashes_raw = data.get("hashes", [])
            hashes = {str(h).strip() for h in hashes_raw if str(h).strip()}
            scope_mode = self._norm_scope(data.get("scope_mode", "local"))
            only_missing = str(data.get("only_missing", "true")).lower() != "false"

            updated = 0
            skipped = 0
            index = self._build_full_index_snapshot()
            for path, meta in index.items():
                if not isinstance(meta, dict):
                    continue
                img_hash = str(meta.get("hash", "") or "")
                if hashes and img_hash not in hashes:
                    continue
                if only_missing and str(meta.get("origin_target", "") or "").strip():
                    skipped += 1
                    continue
                updates = {"origin_target": origin_target}
                if scope_mode:
                    updates["scope_mode"] = scope_mode
                if await self._update_index_path(path, updates):
                    updated += 1

            return json_response({"success": True, "count": updated, "skipped": skipped})
        except Exception as e:
            logger.error(f"作用域来源修复失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_storage_scan(self):
        try:
            return json_response(self._build_storage_report())
        except Exception as e:
            logger.error(f"存储扫描失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_storage_cleanup(self):
        try:
            data = await request.json() or {}
            report = self._build_storage_report(include_items=True)
            sections_raw = data.get("sections")
            if isinstance(sections_raw, list):
                sections = {str(section) for section in sections_raw}
            else:
                sections = {
                    key
                    for key in ("stale_index", "orphan_files", "thumb_cache", "temp_files", "raw_files")
                    if str(data.get(key, "false")).lower() == "true"
                }

            if not sections:
                strategy = str(
                    data.get(
                        "strategy",
                        getattr(self.plugin, "storage_cleanup_strategy", "balanced"),
                    )
                    or "balanced"
                )
                if strategy == "conservative":
                    sections = {"stale_index", "temp_files"}
                elif strategy == "aggressive":
                    sections = {
                        "stale_index",
                        "orphan_files",
                        "thumb_cache",
                        "temp_files",
                        "raw_files",
                    }
                else:
                    sections = {"stale_index", "orphan_files", "thumb_cache", "temp_files"}

            removed: dict[str, int] = {}
            if "stale_index" in sections:
                index = self._build_full_index_snapshot()
                stale_paths: list[str] = []
                for path in index.keys():
                    if not isinstance(path, str):
                        continue
                    # stale_index 语义：物理文件已丢失但索引条目仍存在。
                    # 只删索引条目，绝不删文件——文件已经不在了。
                    try:
                        file_exists = Path(path).resolve().is_file()
                    except Exception:
                        file_exists = Path(path).is_file()
                    if not file_exists:
                        stale_paths.append(path)
                if stale_paths:
                    await self._delete_index_paths(stale_paths)
                removed["stale_index"] = len(stale_paths)

            for key in ("orphan_files", "thumb_cache", "temp_files", "raw_files"):
                if key not in sections:
                    continue
                removed[key] = await self._remove_report_files(
                    report.get(key, {}).get("items", [])
                )

            return json_response(
                {
                    "success": True,
                    "removed": removed,
                    "report": self._build_storage_report(),
                }
            )
        except Exception as e:
            logger.error(f"存储清理失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    # ── VLM Analyze ───────────────────────────────────────────

    async def handle_analyze_image(self):
        """POST /analyze —— 对单张图跑一次视觉识别，只返回结果，不写库。

        三种定位方式，按优先级：hash（已入库）、pending_id（待审核）、base64（新上传）。
        可以额外传 work / character 作为已知信息写进提示词；没传时自动沿用库里已填的
        作品 / 角色，避免让模型重新去猜它本来就知道的事。
        """
        # 这行必须在 try 之前：服务不可用、请求体解析失败都会直接进 finally，
        # 在 try 里初始化会变成 UnboundLocalError，把明确的错误信息盖成 500。
        tmp_file_to_cleanup = None
        try:
            proc = getattr(self.plugin, "image_processor_service", None)
            if not proc:
                return json_response({"success": False, "error": "图片处理服务不可用"})

            data = await request.json() or {}
            img_hash = (data.get("hash", "") or "").strip()
            img_base64 = (data.get("base64", "") or "").strip()
            pending_id = self._optional_int(data.get("pending_id")) or 0

            file_path = None
            source_meta: dict[str, Any] = {}

            # 优先通过 hash 从索引查找文件路径
            if img_hash:
                index = self._get_index()
                for p, m in index.items():
                    if isinstance(m, dict) and m.get("hash") == img_hash:
                        file_path = p
                        source_meta = m
                        break
                if not file_path or not os.path.isfile(file_path):
                    file_path = None
                    source_meta = {}

            # 审核区重新识别：按 pending id 取图片路径
            if not file_path and pending_id > 0 and self._db:
                row = self._db.get_pending(pending_id)
                candidate = str((row or {}).get("path", "") or "")
                if candidate and os.path.isfile(candidate):
                    file_path = candidate
                    source_meta = dict(row or {})

            # 前两种都查不到时，回退到 base64 方式
            if not file_path and img_base64:
                import tempfile

                file_content = self._decode_base64_payload(img_base64)
                if file_content is None:
                    return json_response({"success": False, "error": "图片数据无效"})
                ext = ".png"
                if img_base64.startswith("data:image/jpeg") or img_base64.startswith("data:image/jpg"):
                    ext = ".jpg"
                elif img_base64.startswith("data:image/gif"):
                    ext = ".gif"
                elif img_base64.startswith("data:image/webp"):
                    ext = ".webp"

                tmp = tempfile.NamedTemporaryFile(suffix=ext, delete=False)
                tmp.write(file_content)
                tmp.close()
                file_path = tmp.name
                tmp_file_to_cleanup = file_path

            if not file_path:
                return json_response(
                    {"success": False, "error": "缺少 hash、pending_id 或 base64 图片数据"}
                )

            # 显式传参优先；没传就用库里已有的值，两者都空则不注入
            known = self._known_facts(
                work=data["work"] if "work" in data else source_meta.get("work"),
                character=(
                    data["character"] if "character" in data else source_meta.get("character")
                ),
            )
            cat, tags, desc, _, scenes, overlay_text, emotions = await proc.classify_image(
                event=None,
                file_path=file_path,
                categories=list(self._cfg.categories or []),
                content_filtration=False,
                known=known or None,
            )
            if cat == getattr(proc, "CATEGORY_FILTERED", None):
                return json_response({"success": False, "error": "图片内容审核不通过"})
            if not cat:
                return json_response({"success": False, "error": "无法识别图片分类"})

            return json_response(
                {
                    "success": True,
                    "category": cat,
                    "tags": tags,
                    "description": desc,
                    "scenes": scenes or [],
                    "overlay_text": overlay_text or "",
                    "emotions": emotions or [],
                    # 回传实际注入的已知信息，前端可以直接告诉用户「这次带了什么线索」
                    "known_facts": known,
                }
            )
        except Exception as e:
            logger.error(f"VLM分析失败: {e}", exc_info=True)
            return json_response({"success": False, "error": f"分析失败: {e}"})
        finally:
            if tmp_file_to_cleanup:
                try:
                    os.unlink(tmp_file_to_cleanup)
                except Exception:
                    pass

    # ── Categories ────────────────────────────────────────────

    async def handle_categories(self):
        if request.method == "POST":
            return await self._categories_update()
        return await self._categories_list()

    async def _categories_list(self):
        try:
            cats = {key: 0 for key in self._get_category_keys()}
            for meta in self._get_index().values():
                if isinstance(meta, dict):
                    c = str(meta.get("category", "unknown"))
                    cats[c] = cats.get(c, 0) + 1
            return json_response({"success": True, "categories": cats})
        except Exception as e:
            logger.error(f"获取分类失败: {e}")
            return json_response({"success": False, "error": str(e)})

    async def _categories_update(self):
        try:
            data = await request.json() or {}
            items = data.get("categories", [])
            if not isinstance(items, list) or not items:
                return json_response({"success": False, "error": "分类列表无效"})

            keys: list[str] = []
            info: dict[str, dict] = {}
            seen: set[str] = set()
            for item in items:
                if isinstance(item, dict) and item.get("key"):
                    key = str(item["key"]).strip()
                    if not key or key in seen:
                        continue
                    seen.add(key)
                    keys.append(key)
                    name = str(item.get("name", "")).strip()
                    desc = str(item.get("desc", "")).strip()
                    if name or desc:
                        info[key] = {"name": name, "desc": desc}
                elif isinstance(item, str):
                    key = item.strip()
                    if not key or key in seen:
                        continue
                    seen.add(key)
                    keys.append(key)

            if not keys:
                return json_response({"success": False, "error": "分类列表无效"})

            # Validate the entire batch before saving any configuration.
            for key in keys:
                validate_category_key(key)
                category_path(self._cfg.categories_dir, key)
            if len({key.casefold() for key in keys}) != len(keys):
                return json_response({"success": False, "error": "分类 key 不能存在大小写重名"})

            async with self._category_move_lock:
                removed = set(self._get_category_keys()) - set(keys)
                self.plugin.update_config({"categories": keys})
                if self._get_category_keys() != keys:
                    raise RuntimeError("分类配置保存失败")

                cur_info = dict(getattr(self._cfg, "category_info", {}) or {})
                self._cfg.category_info = {k: cur_info.get(k, {}) for k in keys}
                self._cfg.category_info.update(info)
                self._cfg.ensure_category_dirs(keys)
                self._cfg.save_category_info()
                affected = await self._remove_category_emotions(removed)
            for path in affected:
                await self._refresh_embedding_for_path(path)
            return json_response({"success": True, "categories": keys})
        except Exception as e:
            logger.error(f"更新分类失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_delete_category(self):
        async with self._category_move_lock:
            return await self._delete_category()

    async def _remove_category_emotions(self, removed: set[str]) -> list[str]:
        db = self._db
        if not removed or db is None:
            return []
        affected = await db.remove_emotion_labels(removed)
        if affected:
            self._invalidate_bm25()
        return affected

    async def _delete_category(self):
        try:
            data = await request.json() or {}
            key = str(data.get("key", "")).strip()
            if not key:
                return json_response({"success": False, "error": "分类Key无效"})

            cur_cats = list(self._cfg.categories or [])
            if key not in cur_cats:
                return json_response({"success": False, "error": "分类不存在"})
            if len(cur_cats) <= 1:
                return json_response({"success": False, "error": "至少需要保留1个分类"})

            cat_dir = category_path(self._data_dir / "categories", key)
            updated = [c for c in cur_cats if c != key]
            deleted = 0

            index = self._build_full_index_snapshot()
            # Check every record before the first removal; legacy metadata may
            # contain paths that are no longer inside this category directory.
            for p, m in index.items():
                if isinstance(m, dict) and m.get("category") == key:
                    file = Path(p)
                    if file.is_symlink() or not file.resolve().is_relative_to(cat_dir.resolve()):
                        return json_response({"success": False, "error": "分类中存在越界或链接文件，请先修复索引"})
            deleted_paths: list[str] = []
            for p, m in list(index.items()):
                if not isinstance(m, dict) or m.get("category") != key:
                    continue
                old = Path(p)
                try:
                    if not old.exists() or await safe_remove_file(str(old)):
                        deleted_paths.append(p)
                        deleted += 1
                        h = m.get("hash")
                        if h and hasattr(self.plugin, "image_processor_service"):
                            self.plugin.image_processor_service.invalidate_cache(h)
                except Exception as ex:
                    logger.warning(f"删除分类文件失败: {old}, {ex}")

            if deleted_paths:
                await self._delete_index_paths(deleted_paths)

            if any(
                isinstance(meta, dict) and meta.get("category") == key
                for meta in self._get_index().values()
            ):
                raise RuntimeError("分类中仍有未能删除的图片，已保留分类")
            if cat_dir.exists():
                await asyncio.to_thread(cat_dir.rmdir)

            if key in getattr(self._cfg, "category_info", {}):
                del self._cfg.category_info[key]
                self._cfg.save_category_info()

            self.plugin.update_config({"categories": updated})
            if self._get_category_keys() != updated:
                raise RuntimeError("分类配置保存失败")
            affected = await self._remove_category_emotions({key})
            for path in affected:
                await self._refresh_embedding_for_path(path)

            return json_response(
                {"success": True, "deleted": key, "categories": updated, "deleted_files": deleted}
            )
        except Exception as e:
            logger.error(f"删除分类失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_persona_bindings(self):
        """List persona IDs, or update only the associations the user edited."""
        cfg = self._cfg
        if request.method == "POST":
            try:
                data = await request.json()
            except ValueError:
                data = None
            if (not isinstance(data, dict) or set(data) != {"enabled", "changes"}
                    or not isinstance(data["enabled"], bool) or not isinstance(data["changes"], dict)):
                return json_response({"success": False, "error": "人格设置格式无效"}, status_code=400)
            bindings = persona_bindings(cfg)
            ids = {item["id"] for item in persona_choices(self.plugin)}
            keys = set(cfg.get_characters())
            if self._db:
                keys.update(self._db.get_character_counts())
            for name, value in data["changes"].items():
                if name not in ids or not (value is None or isinstance(value, str) and (not value or value in keys)):
                    return json_response({"success": False, "error": "人格或角色不存在，请刷新后重试"}, status_code=400)
                if value is None:
                    bindings.pop(name, None)
                else:
                    bindings[name] = value
            updates = {"persona_character_isolation": data["enabled"]}
            if data["changes"]:
                updates["persona_character_map"] = [f"{k}={v}" for k, v in bindings.items()]
            if not cfg.update_config(updates):
                return json_response({"success": False, "error": "人格设置保存失败"}, status_code=500)
            logger.info(f"[人格表情库] 隔离={data['enabled']}，已更新 {len(data['changes'])} 项关联")
        return json_response({
            "success": True, "enabled": cfg.persona_character_isolation,
            "personas": persona_choices(self.plugin),
        })

    async def handle_characters(self):
        if request.method == "POST":
            return await self._characters_update()
        return await self._characters_list()

    async def _characters_list(self):
        try:
            counts = self._db.get_character_counts() if self._db and hasattr(self._db, "get_character_counts") else {}
            return json_response(
                {
                    "success": True,
                    "characters": self._build_characters_list(counts),
                    "unassigned": int(counts.get("", 0) or 0),
                }
            )
        except Exception as e:
            logger.error(f"获取角色列表失败: {e}")
            return json_response({"success": False, "error": str(e)})

    async def _characters_update(self):
        try:
            data = await request.json() or {}
            items = data.get("characters", [])
            if not isinstance(items, list):
                return json_response({"success": False, "error": "角色列表无效"})
            keys: list[str] = []
            info: dict[str, dict] = {}
            seen: set[str] = set()
            for item in items:
                if isinstance(item, dict) and item.get("key"):
                    key = self._normalize_character_key(str(item.get("key") or ""))
                    if not key or key in seen:
                        continue
                    seen.add(key)
                    keys.append(key)
                    name = str(item.get("name", "") or "").strip()
                    desc = str(item.get("desc", "") or "").strip()
                    info[key] = {"name": name or key, "desc": desc}
                elif isinstance(item, str):
                    key = self._normalize_character_key(item)
                    if not key or key in seen:
                        continue
                    seen.add(key)
                    keys.append(key)
            self._cfg.characters = keys
            self._cfg.character_info = info
            self._cfg.save_characters()
            self._cfg.save_character_info()
            counts = self._db.get_character_counts() if self._db and hasattr(self._db, "get_character_counts") else {}
            return json_response(
                {
                    "success": True,
                    "characters": self._build_characters_list(counts),
                }
            )
        except Exception as e:
            logger.error(f"更新角色列表失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    async def handle_delete_character(self):
        try:
            data = await request.json() or {}
            key = self._normalize_character_key(str(data.get("key") or ""))
            if not key:
                return json_response({"success": False, "error": "缺少 key"})
            updated = [item for item in self._cfg.get_characters() if item != key]
            info = dict(self._cfg.character_info or {})
            info.pop(key, None)
            if self._db and hasattr(self._db, "clear_character"):
                self._db.clear_character(key)
            self._cfg.characters = updated
            self._cfg.character_info = info
            self._cfg.save_characters()
            self._cfg.save_character_info()
            self._invalidate_bm25()
            return json_response({"success": True, "deleted": key, "characters": updated})
        except Exception as e:
            logger.error(f"删除角色失败: {e}", exc_info=True)
            return json_response({"success": False, "error": str(e)})

    def _work_counts(self) -> dict[str, int]:
        """作品名 -> 数量。优先走 DB 聚合，退化时扫内存索引。"""
        db = self._db
        if db is not None and hasattr(db, "get_work_counts"):
            try:
                return {str(k or ""): int(v or 0) for k, v in (db.get_work_counts() or {}).items()}
            except Exception as e:
                logger.warning(f"统计作品名失败，回退索引扫描: {e}")
        counts: dict[str, int] = {}
        for meta in self._build_full_index_snapshot().values():
            if not isinstance(meta, dict):
                continue
            key = self._normalize_work(meta.get("work", ""))
            counts[key] = counts.get(key, 0) + 1
        return counts

    async def handle_works(self):
        """列出已使用过的作品名及数量，供前端做输入联想。"""
        try:
            counts = self._work_counts()
            works = [
                {"name": name, "count": count}
                for name, count in counts.items()
                if name
            ]
            works.sort(key=lambda item: (-item["count"], item["name"]))
            return json_response(
                {
                    "success": True,
                    "works": works,
                    "unassigned": int(counts.get("", 0) or 0),
                }
            )
        except Exception as e:
            logger.error(f"获取作品列表失败: {e}")
            return json_response({"success": False, "error": str(e)})

    async def handle_get_emotions(self):
        try:
            info = self._cfg.get_category_info()
            return json_response({"success": True, "emotions": info})
        except Exception as e:
            logger.error(f"获取情绪分类失败: {e}")
            return json_response({"success": False, "error": str(e)})
