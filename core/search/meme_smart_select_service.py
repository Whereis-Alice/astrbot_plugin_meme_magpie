"""表情包智能选择服务。"""

import os
import random
import re
import shutil
import time
from typing import Any

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent
from astrbot.api.message_components import Image as MessageImage

from ..events.emoji_delivery import EmojiDeliveryUncertain, send_qq_image_as_sticker
from ..events.event_context import get_event_platform_name, unwrap_event

from .punctuation_emotion import punctuation_emotion_weights
from .text_similarity import calculate_hybrid_similarity, tokenize_for_bm25, _extract_words
from .embedding_service import EmbeddingService

class MemeSmartSelectService:
    """负责智能选择表情包。"""

    # 从 MemeSelector 同步的常量（供内部方法直接使用，避免通过 _selector 委托）
    SMART_FAST_PREFILTER_MIN_CANDIDATES = 48
    SMART_FAST_PREFILTER_TOP_K = 120
    SMART_FAST_PREFILTER_FUZZY_RESERVE = 24
    SMART_BM25_BONUS_WEIGHT = 0.2
    SMART_RECALL_K = 48
    SMART_OVERLAY_RECALL_LIMIT = 16

    # 分段回复兼容：outputpro_split 之类的插件是按图片路径里有没有
    # plugin_stealer 关键字来判断「这张图是表情包」的。我们的包名不在它
    # 的名单里，所以提供一个可选开关，生成带该关键字的等价路径。
    SPLIT_COMPAT_DIRNAME = "plugin_stealer_split_compat"
    SPLIT_COMPAT_KEEP = 64

    def __init__(self, plugin_instance: Any = None) -> None:
        self.plugin = plugin_instance
        self._selector = None
        self._search_engine = None

        # ── Embedding ──
        self._embedding_service = EmbeddingService(plugin_instance) if plugin_instance else None

    def __getattr__(self, name: str):
        """将缺失的属性/方法委托给 MemeSelector。"""
        if self._selector is not None:
            return getattr(self._selector, name)
        raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")

    def _overlay_recall_paths(
        self,
        idx: dict[str, Any],
        context_text: str,
        event: AstrMessageEvent | None,
        limit: int = 16,
    ) -> list[str]:
        """图上文字命中：O(n) 字符串包含，n 通常 <= 容量上限，2C2G 可承受。"""
        ctx = (context_text or "").lower()
        if len(ctx) < 2:
            return []
        hits: list[str] = []
        for file_path, data in idx.items():
            if not isinstance(data, dict):
                continue
            if not self._is_entry_allowed_for_event(data, event):
                continue
            overlay = str(data.get("overlay_text") or "").strip().lower()
            if len(overlay) < 2:
                continue
            matched = overlay in ctx
            if not matched:
                for piece in re.split(r"[\s,，。！？!?、~～]+", overlay):
                    if len(piece) >= 2 and piece in ctx:
                        matched = True
                        break
            if matched:
                hits.append(file_path)
                if len(hits) >= limit:
                    break
        return hits

    def _scene_recall_paths(
        self,
        idx: dict[str, Any],
        context_text: str,
        event: AstrMessageEvent | None,
        limit: int = 16,
    ) -> list[str]:
        """适用对话命中：把 VLM 写的 scenes 当成「适合回复什么话」来匹配。"""
        ctx = (context_text or "").lower()
        if len(ctx) < 2:
            return []
        hits: list[str] = []
        for file_path, data in idx.items():
            if not isinstance(data, dict):
                continue
            if not self._is_entry_allowed_for_event(data, event):
                continue
            for scene in self._parse_tags(data.get("scenes", [])):
                scene_l = str(scene or "").strip().lower()
                if len(scene_l) < 2:
                    continue
                matched = scene_l in ctx
                if not matched:
                    for piece in re.split(r"[\s,，。！？!?、~～]+", scene_l):
                        if len(piece) >= 2 and piece in ctx:
                            matched = True
                            break
                if matched:
                    hits.append(file_path)
                    break
            if len(hits) >= limit:
                break
        return hits

    def _character_names(self, data: dict[str, Any]) -> list[str]:
        key = str(data.get("character") or "").strip()
        if not key:
            return []
        names = [key.lower()]
        cfg = getattr(self.plugin, "plugin_config", None)
        info = (getattr(cfg, "character_info", None) or {}).get(key) if cfg else None
        if isinstance(info, dict):
            name = str(info.get("name") or "").strip()
            if name:
                names.append(name.lower())
        return names

    def _character_match_score(self, query_lower: str, data: dict[str, Any]) -> float:
        if not query_lower:
            return 0.0
        for name in self._character_names(data):
            if len(name) >= 2 and name in query_lower:
                return 1.0
        return 0.0

    @staticmethod
    def _work_match_score(query_lower: str, data: dict[str, Any]) -> float:
        """作品名命中度。作品是比角色更粗的线索，权重也更低。"""
        if not query_lower:
            return 0.0
        work = str(data.get("work") or "").strip().lower()
        if len(work) >= 2 and work in query_lower:
            return 1.0
        return 0.0

    def _ip_match_score(self, query_lower: str, data: dict[str, Any]) -> float:
        """角色或作品任一命中即算命中，用于召回阶段的粗筛。"""
        return max(
            self._character_match_score(query_lower, data),
            self._work_match_score(query_lower, data),
        )

    def _character_recall_paths(
        self,
        idx: dict[str, Any],
        context_text: str,
        event: AstrMessageEvent | None,
        limit: int = 16,
    ) -> list[str]:
        ctx = (context_text or "").lower()
        if len(ctx) < 2:
            return []
        hits: list[str] = []
        for file_path, data in idx.items():
            if not isinstance(data, dict):
                continue
            if not self._is_entry_allowed_for_event(data, event):
                continue
            if self._ip_match_score(ctx, data) >= 1.0:
                hits.append(file_path)
                if len(hits) >= limit:
                    break
        return hits

    async def _recall_candidate_paths(
        self,
        idx: dict[str, Any],
        context_text: str,
        event: AstrMessageEvent | None,
        prior_categories: set[str],
    ) -> tuple[list[str], dict[str, float]]:
        """全文召回，分类只作先验。顺序：图上文字 → 文本嵌入 → BM25 → 分类桶兜底。"""
        recalled: list[str] = []
        embedding_paths: dict[str, float] = {}
        seen: set[str] = set()

        def _add(paths: list[str]) -> None:
            for path in paths:
                canon = self._canon_path(path)
                if not path or canon in seen:
                    continue
                data = idx.get(path) or idx.get(canon)
                if not isinstance(data, dict):
                    continue
                if not self._is_entry_allowed_for_event(data, event):
                    continue
                seen.add(canon)
                recalled.append(path)

        _add(self._overlay_recall_paths(idx, context_text, event, self.SMART_OVERLAY_RECALL_LIMIT))
        _add(self._character_recall_paths(idx, context_text, event, self.SMART_OVERLAY_RECALL_LIMIT))
        _add(self._scene_recall_paths(idx, context_text, event, self.SMART_OVERLAY_RECALL_LIMIT))

        if self._is_embedding_ready() and context_text.strip():
            try:
                emb_results = await self._embedding_service.search(
                    context_text, k=self.SMART_RECALL_K
                )
                emb_paths: list[str] = []
                for path, score in emb_results:
                    embedding_paths[self._canon_path(path)] = score
                    emb_paths.append(path)
                _add(emb_paths)
                if embedding_paths:
                    logger.info(
                        f"[Embedding] 语义召回: context='{context_text[:50]}', topk={len(embedding_paths)}"
                    )
            except Exception as e:
                logger.warning(f"[Embedding] auto-emoji 语义召回异常: {e}")
        elif not self._is_embedding_ready():
            logger.debug("[Embedding] auto-emoji: 嵌入未就绪，改走 BM25/分类兜底")

        if len(recalled) < self.SMART_RECALL_K and context_text.strip():
            try:
                if self._search_engine._bm25_dirty or self._search_engine._bm25_index is None:
                    await self._search_engine._build_bm25_index(idx)
                tokens = tokenize_for_bm25(context_text)
                if tokens and self._search_engine._bm25_index is not None:
                    top = self._search_engine._bm25_index.get_top_k(
                        list(tokens), k=self.SMART_RECALL_K
                    )
                    bm25_paths = []
                    for doc_idx, _score in top:
                        if doc_idx < len(self._search_engine._bm25_doc_paths):
                            bm25_paths.append(self._search_engine._bm25_doc_paths[doc_idx])
                    _add(bm25_paths)
            except Exception as e:
                logger.debug(f"[BM25] auto-emoji 召回失败: {e}")

        if not recalled and prior_categories:
            for file_path, data in idx.items():
                if not isinstance(data, dict):
                    continue
                if self._get_category_from_data(data) not in prior_categories:
                    continue
                _add([file_path])
                if len(recalled) >= self.SMART_RECALL_K:
                    break

        return recalled[: max(self.SMART_RECALL_K, self.SMART_OVERLAY_RECALL_LIMIT)], embedding_paths

    async def _select_emoji_smart_impl(
        self,
        category: str,
        context_text: str,
        candidate_categories: list[str] | None = None,
        event: AstrMessageEvent | None = None,
    ) -> str | None:
        """智能选择表情包实现（内部方法）。"""
        try:
            idx = self._get_index()
            if not idx:
                return None

            allowed_categories = {
                item for item in (candidate_categories or [category]) if item
            }
            get_turn_state = getattr(self.plugin, "_emoji_turn_state", None)
            turn_state = get_turn_state(event) if event is not None and callable(get_turn_state) else None
            reply_text = getattr(turn_state, "passive_reply", None) or ""
            punctuation_weights = punctuation_emotion_weights(reply_text, list(allowed_categories))
            candidates = []
            low_score_candidates = []
            context_lower = context_text.lower()
            context_words = _extract_words(context_text)
            query_tokens = tokenize_for_bm25(context_text)
            query_token_set = set(query_tokens)

            recalled_paths, embedding_paths = await self._recall_candidate_paths(
                idx, context_text, event, allowed_categories
            )
            if not recalled_paths:
                return None

            prefiltered_entries: list[
                tuple[str, dict[str, Any], str, list[str], list[str], tuple[str, ...], float]
            ] = []
            for file_path in recalled_paths:
                data = idx.get(file_path) or idx.get(self._canon_path(file_path))
                if not isinstance(data, dict):
                    continue
                entry_category = self._get_category_from_data(data)
                tags = self._parse_tags(data.get("tags", []))
                scenes = self._parse_tags(data.get("scenes", []))
                overlay = str(data.get("overlay_text") or "")
                entry_text = " ".join(
                    [overlay, entry_category, str(data.get("desc", "") or "")] + tags + scenes
                )
                entry_tokens = tokenize_for_bm25(entry_text)
                fast_score = 0.0
                if query_token_set and entry_tokens:
                    overlap = query_token_set & set(entry_tokens)
                    if overlap:
                        fast_score = len(overlap) / max(1, len(query_token_set))
                prefiltered_entries.append(
                    (file_path, data, entry_category, tags, scenes, entry_tokens, fast_score)
                )

            SMART_EARLY_STOP_COUNT = 5
            SMART_EARLY_STOP_THRESHOLD = 0.7

            for file_path, data, entry_category, tags, scenes, _, fast_score in prefiltered_entries:
                desc, tag_words, scene_words, _, _ = self._prepare_entry_text_features(
                    entry_category,
                    str(data.get("desc", "")),
                    tuple(tags),
                    tuple(scenes),
                    str(data.get("overlay_text") or ""),
                    str(data.get("character") or ""),
                    str(data.get("work") or ""),
                )
                desc_score = calculate_hybrid_similarity(context_text, desc)
                if desc_score < 0.25:
                    desc_words = _extract_words(desc)
                    overlap = context_words & desc_words
                    bigram_hits = sum(1 for w in overlap if len(w) >= 2)
                    unigram_hits = len(overlap) - bigram_hits
                    boost = bigram_hits * 0.25 + unigram_hits * 0.1
                    if boost > 0:
                        desc_score = max(desc_score, min(1.0, boost))

                tag_score = 0.0
                if tags:
                    matched_tags = sum(1 for tag in tags if tag in context_lower)
                    tag_score = min(1.0, matched_tags / max(len(tags), 1))
                    if context_words & tag_words:
                        tag_score = min(1.0, tag_score + 0.3)

                scene_score = 0.0
                if scenes:
                    matched_scenes = sum(1 for scene in scenes if scene in context_lower)
                    scene_score = min(1.0, matched_scenes / max(len(scenes), 1))
                    if context_words & scene_words:
                        scene_score = min(1.0, scene_score + 0.35)

                overlay = str(data.get("overlay_text") or "").strip().lower()
                overlay_score = 0.0
                if overlay:
                    if overlay in context_lower:
                        overlay_score = 1.0
                    else:
                        pieces = [
                            piece
                            for piece in re.split(r"[\s,，。！？!?、~～]+", overlay)
                            if len(piece) >= 2
                        ]
                        hits = sum(1 for piece in pieces if piece in context_lower)
                        if hits:
                            overlay_score = min(1.0, hits / max(len(pieces), 1) + 0.35)

                entry_emotions = set(self._parse_tags(data.get("emotions", [])))
                if not entry_emotions and entry_category:
                    entry_emotions = {entry_category}
                if entry_category in allowed_categories or (entry_emotions & allowed_categories):
                    category_bonus = 0.04
                else:
                    category_bonus = 0.0
                use_count_bonus = min(0.08, int(data.get("use_count", 0) or 0) * 0.01)
                bm25_bonus = fast_score * self.SMART_BM25_BONUS_WEIGHT
                favorite_bonus = 0.3 if data.get("is_favorite") else 0.0
                character_score = self._character_match_score(context_lower, data)
                work_score = self._work_match_score(context_lower, data)
                embedding_bonus = embedding_paths.get(
                    self._canon_path(file_path), 0.0
                ) * 0.25
                base_score = (
                    overlay_score * 0.28
                    + desc_score * 0.18
                    + tag_score * 0.05
                    + scene_score * 0.25
                    + character_score * 0.24
                    + work_score * 0.14
                    + category_bonus
                    + use_count_bonus
                    + bm25_bonus
                    + favorite_bonus
                    + embedding_bonus
                )

                if base_score < 0.15:
                    if desc_score > 0.1:
                        history_penalty = self._calculate_recent_penalty(
                            entry_category, self._canon_path(file_path)
                        )
                        adjusted_score = max(0.0, desc_score - history_penalty)
                        if adjusted_score > 0.05:
                            low_score_candidates.append(
                                (
                                    file_path,
                                    adjusted_score,
                                    desc_score,
                                    0.0,
                                    0.0,
                                    entry_category,
                                )
                            )
                    continue

                diversity_bonus = random.uniform(0, 0.15)
                canon_path = self._canon_path(file_path)
                history_penalty = self._calculate_recent_penalty(entry_category, canon_path)

                punctuation_bonus = max(
                    (punctuation_weights.get(emotion, 0.0) for emotion in entry_emotions | {entry_category}),
                    default=0.0,
                )
                final_score = max(0.0, base_score + diversity_bonus + punctuation_bonus - history_penalty)
                if final_score > 0.1:
                    candidates.append(
                        (
                            file_path,
                            final_score,
                            desc_score,
                            tag_score,
                            scene_score,
                            entry_category,
                        )
                    )

                # 提前终止：若已有足够高分候选，跳过剩余低相关条目
                high_quality = [c for c in candidates if c[1] >= SMART_EARLY_STOP_THRESHOLD]
                if len(high_quality) >= SMART_EARLY_STOP_COUNT:
                    break

            if not candidates:
                candidates = low_score_candidates

            if not candidates:
                return None

            candidates.sort(key=lambda item: item[1], reverse=True)
            top_candidates = candidates[: min(3, len(candidates))]
            if len(top_candidates) > 1:
                weights = [item[1] for item in top_candidates]
                total_weight = sum(weights)
                if total_weight > 0:
                    selected = random.choices(top_candidates, weights=weights, k=1)[0]
                    self._update_recent_usage(selected[5], selected[0])
                    return selected[0]

            result = candidates[0]
            self._update_recent_usage(result[5], result[0])
            logger.debug(
                f"[智能选择] 分类={category}, 候选数={len(candidates)}, "
                f"结果={result[5]}, 分数={result[1]:.2f} (desc={result[2]:.2f}, tag={result[3]:.2f}, scene={result[4]:.2f})"
            )
            return result[0]

        except Exception as e:
            logger.error(f"智能选择失败: {e}")
            return None

    @staticmethod
    def _parse_tags(raw_tags: Any) -> list[str]:
        """安全解析 tags 字段，兼容字符串和列表类型。"""
        if isinstance(raw_tags, str):
            return [t.strip().lower() for t in raw_tags.split(",") if t.strip()]
        if isinstance(raw_tags, list):
            return [str(t).lower() for t in raw_tags if t]
        return []

    # ═══════════════════════════════════════════════════
    #  嵌入检索
    # ═══════════════════════════════════════════════════

    def _is_embedding_ready(self) -> bool:
        """嵌入检索是否就绪。"""
        if not self._embedding_service:
            return False
        return self._embedding_service.is_available()

    def _invalidate_embedding_index(self) -> None:
        """标记嵌入索引为过期（新增/删除 emoji 时调用）。"""
        if self._embedding_service:
            self._embedding_service.invalidate_cache()

    async def search_images(
        self,
        query: str,
        limit: int = 1,
        idx: dict | None = None,
        event: AstrMessageEvent | None = None,
        *,
        character: str = "",
        local_only: bool = False,
    ) -> list[tuple[str, str, str, str]]:
        """根据查询词搜索图片（图上文字/角色 → 嵌入 → BM25）。"""
        try:
            if idx is None:
                idx = self._get_index()
            corpus = idx
            if character:
                key = character.casefold()
                idx = {
                    path: data for path, data in idx.items()
                    if isinstance(data, dict)
                    and any(name.casefold() == key for name in self._character_names(data))
                }
                if not idx:
                    return []
            results: list[tuple[str, str, str, str]] = []
            seen_paths: set[str] = set()

            def _append_path(file_path: str) -> bool:
                if not file_path or file_path in seen_paths:
                    return len(results) >= limit
                data = idx.get(file_path)
                if not isinstance(data, dict):
                    return False
                if not self._is_entry_allowed_for_event(data, event):
                    return False
                seen_paths.add(file_path)
                desc = str(data.get("desc", "") or "")
                category = self._get_category_from_data(data)
                tags = self._parse_tags(data.get("tags", []))
                results.append((file_path, desc, category, ", ".join(tags)))
                return len(results) >= limit

            if idx and query.strip():
                for path in self._overlay_recall_paths(idx, query, event, self.SMART_OVERLAY_RECALL_LIMIT):
                    if _append_path(path):
                        return results
                for path in self._character_recall_paths(idx, query, event, self.SMART_OVERLAY_RECALL_LIMIT):
                    if _append_path(path):
                        return results

            # ── 嵌入检索路径 ──
            if not local_only and self._is_embedding_ready():
                embedding_results = await self._embedding_service.search(query, limit * 5)
                if embedding_results:

                    recently_used_paths: set[str] = set()
                    for cat_paths in self._recent_usage.values():
                        recently_used_paths.update(cat_paths)

                    for file_path, _cos_sim in embedding_results:
                        if file_path in recently_used_paths:
                            continue
                        if _append_path(file_path):
                            logger.debug(f"[Embedding] 嵌入检索命中 {len(results)} 条, query='{query}'")
                            return results
                    if results:
                        logger.debug(f"[Embedding] 嵌入检索命中 {len(results)} 条, query='{query}'")
                        return results
                    # 嵌入结果都被过滤掉了，降级 BM25
                    logger.debug("[Embedding] 嵌入结果均被过滤，降级 BM25")
                else:
                    logger.debug("[Embedding] 嵌入检索无结果，降级 BM25")
            elif not local_only:
                logger.debug("[Embedding] 嵌入检索不可用，走 BM25")

            # ── BM25 降级路径 ──
            # 安全网：即便写入路径遗漏了 _invalidate_bm25_index，
            # 也会在签名与当前语料不一致时强制重建，避免使用过期的 BM25 索引。
            need_rebuild = (
                self._search_engine._bm25_dirty
                or self._search_engine._bm25_index is None
            )
            if not need_rebuild:
                try:
                    current_sig = self._search_engine._compute_bm25_signature(
                        corpus,
                        prefer_db_signature=True,
                    )
                    if current_sig and current_sig != self._search_engine._bm25_signature:
                        need_rebuild = True
                except Exception:
                    pass
            if need_rebuild:
                await self._search_engine._build_bm25_index(corpus)

            if self._search_engine._bm25_index is None or not self._search_engine._bm25_doc_paths:
                return await self._search_images_fallback(query, limit, idx, event)

            query_tokens = tokenize_for_bm25(query)
            if not query_tokens:
                return await self._search_images_fallback(query, limit, idx, event)

            bm25_results = self._search_engine._bm25_index.get_top_k(query_tokens, k=limit * 5)
            logger.debug(
                f"[BM25] 查询='{query}', tokens={query_tokens}, top_doc_scores={bm25_results[:10]}"
            )

            recently_used_paths: set[str] = set()
            for cat_paths in self._recent_usage.values():
                recently_used_paths.update(cat_paths)

            for doc_idx, bm25_score in bm25_results:
                if doc_idx >= len(self._search_engine._bm25_doc_paths):
                    continue
                file_path = self._search_engine._bm25_doc_paths[doc_idx]
                if file_path in recently_used_paths:
                    continue
                if _append_path(file_path):
                    break

            if results:
                return results

            return await self._search_images_fallback(query, limit, idx, event)

        except Exception as e:
            logger.error(f"BM25 搜索图片失败: {e}")
            return await self._search_images_fallback(query, limit, idx, event)

    async def _search_images_fallback(
        self,
        query: str,
        limit: int = 1,
        idx: dict | None = None,
        event: AstrMessageEvent | None = None,
    ) -> list[tuple[str, str, str, str]]:
        """委托给 MemeSearchEngine。"""
        return await self._search_engine._search_images_fallback(query, limit, idx, event)

    def _score_entry(
        self,
        query_lower: str,
        query_tokens: list[str],
        category: str,
        desc: str,
        tags: list[str],
        max_str_len: int,
        tag_words: frozenset[str] | None = None,
    ) -> int:
        """委托给 MemeSearchEngine。"""
        return self._search_engine._score_entry(
            query_lower, query_tokens, category, desc, tags, max_str_len, tag_words
        )

    async def smart_search(
        self,
        query: str,
        limit: int = 5,
        idx: dict | None = None,
        event: AstrMessageEvent | None = None,
        *,
        character: str = "",
        local_only: bool = False,
    ) -> list[tuple[str, str, str, str]]:
        """智能搜索表情包（带多级 fallback）。

        搜索顺序：
        1) 展开查询中的情绪别名（如"有点无语" -> "有点无语 dumb"）后搜索
        2) 分别用命中的分类搜索
        3) 模糊匹配到分类（相似度阈值 0.4）

        Args:
            query: 搜索关键词
            limit: 返回结果数量
            idx: 索引缓存，为 None 时自动加载

        Returns:
            list[tuple[path, desc, emotion, tags]]
        """
        query = str(query or "").strip()
        if not query:
            return []

        cfg = self.plugin.plugin_config
        keyword_map_getter = getattr(cfg, "get_keyword_map", None)
        keyword_map = keyword_map_getter() if callable(keyword_map_getter) else {}
        query_folded = query.casefold()
        mapped_categories: list[str] = []
        if isinstance(keyword_map, dict):
            # 长词优先；单字和英文别名只做精确匹配，避免“可爱”误命中“爱”、
            # “emotion”误命中“emo”。中文多字别名允许出现在自然短句中。
            aliases = sorted(keyword_map.items(), key=lambda item: len(str(item[0])), reverse=True)
            for raw_alias, raw_category in aliases:
                alias = str(raw_alias or "").strip().casefold()
                category = str(raw_category or "").strip()
                if not alias or not category:
                    continue
                exact_only = len(alias) <= 1 or alias.isascii()
                matched = query_folded == alias if exact_only else alias in query_folded
                if matched and category not in mapped_categories:
                    mapped_categories.append(category)

        # 将分类 key 加入原查询，使只有英文分类、缺少中文描述的旧索引也能被召回。
        expanded_query = " ".join([query, *mapped_categories])
        options: dict[str, Any] = {"character": character} if character else {}
        if local_only:
            # The mode follows every retry, without changing concurrent chat searches.
            options["local_only"] = True
        results = await self.search_images(
            expanded_query,
            limit=limit,
            idx=idx,
            event=event,
            **options,
        )
        if results:
            return results

        # 若组合查询没有命中，逐个分类重试，避免多个先验相互稀释。
        for mapped_category in mapped_categories:
            results = await self.search_images(
                mapped_category,
                limit=limit,
                idx=idx,
                event=event,
                **options,
            )
            if results:
                return results

        # 最后模糊匹配到分类。
        best_match = self._find_best_category_match(query, threshold=0.4)
        if best_match:
            results = await self.search_images(
                best_match, limit=limit, idx=idx, event=event, **options
            )

        return results

    def _find_best_category_match(self, query: str, threshold: float = 0.4) -> str | None:
        """委托给 MemeSearchEngine。"""
        return self._search_engine._find_best_category_match(query, threshold)

    def find_similar_categories(self, query: str, top_n: int = 3) -> list[str]:
        """委托给 MemeSearchEngine。"""
        return self._search_engine.find_similar_categories(query, top_n)

    async def _encode_emoji(self, emoji_path: str) -> str | None:
        """将表情包文件编码为 base64，失败返回 None。"""
        if not emoji_path or not isinstance(emoji_path, str):
            logger.warning(f"[表情包编码] 无效的文件路径: {emoji_path!r}")
            return None
        if not os.path.exists(emoji_path):
            logger.warning(f"表情包文件不存在: {emoji_path}")
            return None
        image_processor = self.plugin.image_processor_service
        if not image_processor:
            logger.warning("[表情包编码] image_processor_service 未初始化")
            return None
        try:
            return await image_processor._file_to_gif_base64(emoji_path)
        except Exception as e:
            logger.error(f"编码表情包失败: {emoji_path}, {e}")
            return None

    async def _try_send_telegram_sticker(self, event: AstrMessageEvent, emoji_path: str) -> bool:
        """Telegram 平台优先尝试以贴纸发送，失败返回 False 供上层回退。"""
        if get_event_platform_name(event) != "telegram":
            return False

        client = getattr(event, "client", None)
        if client is None or not hasattr(client, "send_sticker"):
            return False

        if not emoji_path or not os.path.exists(emoji_path):
            return False

        chat_id = ""
        try:
            chat_id = str(event.get_group_id() or "").strip()
        except Exception:
            chat_id = ""
        if not chat_id:
            try:
                chat_id = str(event.get_sender_id() or "").strip()
            except Exception:
                chat_id = ""
        if not chat_id:
            return False

        message_thread_id = None
        if "#" in chat_id:
            chat_id, thread_part = chat_id.split("#", 1)
            thread_part = str(thread_part or "").strip()
            if thread_part:
                try:
                    message_thread_id = int(thread_part)
                except Exception:
                    message_thread_id = thread_part

        payload = {"chat_id": chat_id, "sticker": emoji_path}
        if message_thread_id is not None:
            payload["message_thread_id"] = message_thread_id

        try:
            await client.send_sticker(**payload)
            logger.debug(f"[MemeThief] Telegram 已按贴纸发送: {emoji_path}")
            return True
        except Exception as e:
            logger.debug(f"[MemeThief] Telegram 贴纸发送失败，将回退图片发送: {e}")
            return False

    def _should_send_file_directly(self, event: AstrMessageEvent) -> bool:
        """Prefer local file sends when GIF coercion is disabled and the adapter is friendly."""
        if get_event_platform_name(event) == "lark":
            return True
        if getattr(self.plugin, "send_meme_as_gif", True):
            return False

        return get_event_platform_name(event) != "aiocqhttp"

    async def _send_emoji_file_directly(self, event: AstrMessageEvent, emoji_path: str) -> bool:
        """Attempt the lowest-overhead file send path and let callers fall back on failure."""
        if not self._should_send_file_directly(event):
            return False
        if not emoji_path or not os.path.exists(emoji_path):
            return False

        try:
            make_result = getattr(event, "make_result", None)
            if not callable(make_result):
                return False

            result = make_result()
            if result is None or not hasattr(result, "file_image"):
                return False

            payload = result.file_image(emoji_path)
            if payload is None:
                payload = result
            if hasattr(payload, "stop_event"):
                payload = payload.stop_event()

            await event.send(payload)
            return True
        except Exception as e:
            logger.debug(f"[MemeThief] file_image 发送失败，回退 base64: {e}")
            return False

    async def _append_emoji_to_result(
        self, event: AstrMessageEvent, result: Any, emoji_path: str
    ) -> bool:
        """Append an emoji to an existing result, preferring file sends when safe."""
        if self._should_send_file_directly(event) and hasattr(result, "file_image"):
            try:
                result.file_image(emoji_path)
                return True
            except Exception as e:
                logger.debug(f"[MemeThief] result.file_image 失败，回退 base64: {e}")

        b64 = await self._encode_emoji(emoji_path)
        if not b64 or not self._passive_source_current(event, expected_result=result):
            return False
        result.base64_image(b64)
        # base64 组件本身不带本地路径，这里补一个：分段回复类插件会读
        # path/file 判断「这张图是表情包」，缺了就会被当普通图片处理。
        try:
            chain = getattr(result, "chain", None)
            if isinstance(chain, list) and chain:
                last = chain[-1]
                if isinstance(last, MessageImage) and not getattr(last, "path", ""):
                    last.path = emoji_path
        except Exception as e:
            logger.debug(f"[MemeThief] 补写表情本地路径失败（不影响发送）: {e}")
        return True

    async def send_emoji_message(self, event: AstrMessageEvent, emoji_path: str) -> str | None:
        """Send a single emoji using the fastest compatible path."""
        event = unwrap_event(event)
        if await self._try_send_telegram_sticker(event, emoji_path):
            return "telegram_sticker"

        if await send_qq_image_as_sticker(event, emoji_path, plugin=self.plugin):
            return "qq_sticker"

        if await self._send_emoji_file_directly(event, emoji_path):
            return "file_image"

        from astrbot.api.event import MessageChain
        from astrbot.api.message_components import Image as ImageComponent

        b64 = await self._encode_emoji(emoji_path)
        if not b64:
            return None

        await event.send(MessageChain([ImageComponent.fromBase64(b64)]))
        return "base64_image"

    async def send_emoji_with_text(
        self, event: AstrMessageEvent, emoji_path: str, cleaned_text: str
    ) -> bool:
        """Send one emoji message in the fastest compatible format."""
        event = unwrap_event(event)
        try:
            # active_sent means an emoji was actually sent, not merely auto-claimed.
            if self.plugin._emoji_turn_state(event).is_active_sent():
                logger.debug("[MemeThief] 已主动发送过表情包，跳过自动发送")
                return False

            if not self._check_group_allowed(event) or not self._passive_source_current(event):
                return False

            send_mode = await self.send_emoji_message(event, emoji_path)
            if not send_mode:
                return False

            try:
                await self.record_emoji_usage(emoji_path, trigger="auto")
            except Exception as e:
                logger.debug(f"[MemeThief] 记录表情包使用失败: {e}")
            logger.debug(f"[MemeThief] 已发送表情包 ({send_mode}): {emoji_path}")
            return True

        except EmojiDeliveryUncertain:
            self.plugin._emoji_turn_state(event).delivery_uncertain = True
            return False
        except Exception as e:
            logger.error(f"发送表情包失败: {e}", exc_info=True)
            return False

    def _passive_source_current(
        self, event: AstrMessageEvent, *, expected_result: Any | None = None,
    ) -> bool:
        engine = getattr(self.plugin, "_emoji_sender_engine", None)
        return engine is None or engine.is_auto_emoji_source_current(event, expected_result=expected_result)

    def _split_compat_path(self, emoji_path: str) -> str:
        """按需生成一个「路径里含 plugin_stealer 关键字」的等价文件路径。

        未开启 auto_meme_attach_compat_split 时原样返回。开启后把表情硬链接
        （同盘失败则复制）到插件数据目录下的兼容子目录，原文件不动，库里的
        路径也不变；生成失败一律退回原路径，不影响正常发送。
        """
        if not getattr(self.plugin, "auto_meme_attach_compat_split", False):
            return emoji_path
        if not emoji_path or not os.path.exists(emoji_path):
            return emoji_path
        try:
            base_dir = getattr(self.plugin, "base_dir", None)
            if base_dir is None:
                return emoji_path
            compat_dir = os.path.join(str(base_dir), self.SPLIT_COMPAT_DIRNAME)
            os.makedirs(compat_dir, exist_ok=True)
            target = os.path.join(compat_dir, os.path.basename(emoji_path))
            # 先清理再写入。硬链接和 copy2 都会继承原图的 mtime；若写入后再按
            # mtime 清理，一张很老的表情会刚建好就被当成“最旧缓存”删掉。
            self._prune_split_compat_dir(compat_dir)
            self._refresh_split_compat_target(emoji_path, target)
            return target
        except Exception as e:
            logger.debug(f"[MemeThief] 生成分段回复兼容路径失败，按原路径附加: {e}")
            return emoji_path

    @staticmethod
    def _refresh_split_compat_target(source: str, target: str) -> None:
        """用当前源文件刷新兼容文件，同时更新目录项的创建/变更时间。"""

        temp_target = f"{target}.tmp-{os.getpid()}-{time.time_ns()}"
        try:
            try:
                os.link(source, temp_target)
            except Exception:
                shutil.copy2(source, temp_target)
            os.replace(temp_target, target)
        finally:
            try:
                os.remove(temp_target)
            except OSError:
                pass

    def _prune_split_compat_dir(self, compat_dir: str) -> None:
        """兼容目录只保留最近使用的若干个文件，避免无限堆积。"""
        try:
            entries = [
                entry
                for entry in os.scandir(compat_dir)
                if entry.is_file(follow_symlinks=False)
            ]
            if len(entries) <= self.SPLIT_COMPAT_KEEP:
                return
            # ctime 才是缓存条目的建立/刷新时间；mtime 可能来自原图，不能代表新旧。
            entries.sort(key=lambda e: (e.stat().st_ctime, e.stat().st_mtime), reverse=True)
            for entry in entries[self.SPLIT_COMPAT_KEEP :]:
                try:
                    os.remove(entry.path)
                except Exception:
                    continue
        except Exception as e:
            logger.debug(f"[MemeThief] 清理分段回复兼容目录失败: {e}")

    @staticmethod
    def _same_local_path(value: object, target_abs: str) -> bool:
        """比较组件里的路径字段和目标文件是否指向同一个文件。"""
        text = str(value or "")
        if not text or not target_abs:
            return False
        if text.startswith("file:///"):
            text = text[8:]
        elif text.startswith("base64://"):
            return False
        try:
            return os.path.normcase(os.path.abspath(text)) == target_abs
        except Exception:
            return False

    @classmethod
    def _result_has_image_path(cls, result: Any, emoji_path: str) -> bool:
        """判断消息链里是否已经附加过这张表情（hook 会被重复触发）。"""
        chain = getattr(result, "chain", None)
        if not isinstance(chain, list) or not emoji_path:
            return False
        try:
            target_abs = os.path.normcase(os.path.abspath(emoji_path))
        except Exception:
            return False
        for comp in chain:
            if not isinstance(comp, MessageImage):
                continue
            if cls._same_local_path(getattr(comp, "path", ""), target_abs):
                return True
            if cls._same_local_path(getattr(comp, "file", ""), target_abs):
                return True
        return False

    async def attach_emoji_to_result(
        self,
        event: AstrMessageEvent,
        result: Any,
        emotions: list[str],
        cleaned_text: str,
    ) -> str | None:
        """挑一张表情并追加到主回复的消息链末尾，成功返回附加用的路径。

        用于 attach 投递模式：表情不再单独发一条，而是成为这条回复的一部分，
        分段回复类插件因此能看见它并统一编排。实际发送由 AstrBot 的发送阶段完成。
        """
        emoji_path = await self.pick_emoji_only(event, emotions, cleaned_text)
        if not emoji_path:
            return None
        return await self.attach_selected_emoji(event, result, emoji_path)

    async def attach_selected_emoji(
        self, event: AstrMessageEvent, result: Any, emoji_path: str,
    ) -> str | None:
        """Append an already selected image using the existing delivery adapter."""
        if not self._passive_source_current(event, expected_result=result):
            return None
        attach_path = self._split_compat_path(emoji_path)
        if self._result_has_image_path(result, attach_path):
            logger.debug("[MemeThief] 消息链里已有这张表情，跳过重复附加")
            return attach_path
        markdown_ready = False
        get_markdown_service = getattr(self.plugin, "_get_qq_markdown_delivery_service", None)
        if callable(get_markdown_service):
            # Resolve uploads before appending the image. An attach timeout
            # must not leave an image in the reply and also schedule a fallback.
            markdown_ready = await get_markdown_service().prepare_attachment(
                event, emoji_path, attach_path
            )
            # Uploads yield to configuration and scope changes. A denied
            # Markdown preparation must not send the same image via fallback.
            selector = getattr(self.plugin, "meme_selector", None)
            path_allowed = getattr(selector, "is_path_allowed_for_event", None)
            send_allowed = getattr(self.plugin, "is_send_enabled_for_event", None)
            if (
                callable(path_allowed) and not path_allowed(emoji_path, event)
            ) or (
                callable(send_allowed) and not send_allowed(event)
            ):
                return None
        if not self._passive_source_current(event, expected_result=result):
            return None
        if not await self._append_emoji_to_result(event, result, attach_path):
            return None
        if markdown_ready:
            result.use_markdown_ = True
            result.use_t2i_ = False
        return attach_path

    async def pick_emoji_only(
        self,
        event: AstrMessageEvent,
        emotions: list[str],
        cleaned_text: str,
    ) -> str | None:
        """只挑表情不发送，返回本地文件路径。

        供 attach 投递模式使用：那条路径要把表情追加到主回复的消息链里，
        发送动作由 AstrBot 的发送阶段统一完成，这里不能自己发。
        门控（群白名单、本轮是否已主动发过）与 try_send_emoji 保持一致。
        """
        event = unwrap_event(event)
        if not self._check_group_allowed(event):
            return None
        if self.plugin._emoji_turn_state(event).is_active_sent():
            logger.debug("[MemeThief] 本轮已主动发过表情，attach 模式跳过选图")
            return None

        priors = [item for item in (emotions or []) if item]
        primary = priors[0] if priors else ""
        emoji_path = await self.plugin.meme_selector.select_emoji(
            primary,
            cleaned_text,
            event=event,
            extra_categories=priors,
        )
        if not emoji_path:
            logger.debug("[MemeThief] attach 模式未匹配到表情包")
            return None
        return emoji_path

    async def try_send_emoji(
        self,
        event: AstrMessageEvent,
        emotions: list[str],
        cleaned_text: str,
    ) -> bool:
        """尝试发送表情包。多个情绪作为先验一次召回，不再按桶逐个试。

        注意：概率判定由 Main 在调用前通过 _resolve_auto_emoji_turn_permission 完成，
        本方法只负责选图和发图。
        """
        event = unwrap_event(event)
        if not self._check_group_allowed(event):
            return False

        if self.plugin._emoji_turn_state(event).is_active_sent():
            logger.debug("[MemeThief] 检测到已发送，跳过表情发送")
            return False

        priors = [item for item in (emotions or []) if item]
        primary = priors[0] if priors else ""
        emoji_path = await self.plugin.meme_selector.select_emoji(
            primary,
            cleaned_text,
            event=event,
            extra_categories=priors,
        )
        if emoji_path:
            sent = await self.send_emoji_with_text(event, emoji_path, cleaned_text)
            if sent:
                if priors:
                    logger.debug(
                        "已发送表情包：情绪先验=["
                        + ", ".join(priors)
                        + "]，按文本/图上文字/角色/BM25 综合匹配"
                    )
                else:
                    logger.debug("已发送表情包：情绪先验=无，按文本/图上文字/角色/BM25 匹配")
                return True

        logger.debug("[MemeThief] 未匹配到表情包")
        return False
