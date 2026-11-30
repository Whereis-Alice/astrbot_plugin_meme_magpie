"""平台相关的表情包投递优化。"""

import os
from typing import Any

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, MessageChain
from astrbot.api.message_components import Image


class EmojiDeliveryUncertain(RuntimeError):
    """The QQ gateway may have sent the sticker before its receipt timed out."""


async def send_qq_image_as_sticker(
    event: AstrMessageEvent,
    file_path: str,
    summary: str = "[动画表情]",
    plugin: Any = None,
) -> bool:
    """在 QQ (aiocqhttp) 平台把图片按「表情」发出去。

    除了改 summary 外显，还会把 sub_type / subType 一起标成 1，这样 LLBot、
    NapCat、SnowLuma 等实现都会把它当表情而不是普通图片渲染。
    """
    try:
        from astrbot.core.platform.sources.aiocqhttp.aiocqhttp_message_event import (
            AiocqhttpMessageEvent,
        )
    except ImportError:
        return False
    if not isinstance(event, AiocqhttpMessageEvent):
        return False
    if not file_path or not os.path.exists(file_path):
        return False
    # 默认按表情发送；关闭后返回 False，让调用方走标准图片发送路径。
    if not bool(getattr(plugin, "send_meme_as_qq_sticker", True)):
        return False

    try:
        file_source: str = file_path
        if plugin and getattr(plugin, "send_meme_as_gif", False):
            image_processor = getattr(plugin, "image_processor_service", None)
            if image_processor:
                encoded = await image_processor._file_to_gif_base64(file_path)
                if encoded:
                    file_source = f"base64://{encoded}"
        chain = MessageChain(chain=[Image(file=file_source)])
        onebot_message = await event._parse_onebot_json(chain)
        data = onebot_message[0]["data"]
        # 各家 OneBot 实现读的字段不一样：LLBot 只认 camelCase 的 subType，
        # NapCat / SnowLuma 只认 snake_case 的 sub_type，summary 则是外显文案。
        # 三个键一起写，谁都能识别成“表情”，多余的键各家都会忽略。
        data["summary"] = summary
        data["sub_type"] = 1
        data["subType"] = 1
    except Exception as e:
        logger.warning(f"构建 QQ 表情消息失败，将回退为普通图片发送: {e}")
        return False

    try:
        await event.bot.send(event.message_obj.raw_message, onebot_message)
    except Exception as e:
        if "waitforselfecho timeout" in str(e).casefold():
            logger.warning("QQ 表情发送回执超时，发送状态待确认，停止补发")
            raise EmojiDeliveryUncertain("QQ 表情发送状态待确认") from e
        logger.warning(f"QQ 表情投递失败，将回退为普通图片发送: {e}")
        return False
    return True
