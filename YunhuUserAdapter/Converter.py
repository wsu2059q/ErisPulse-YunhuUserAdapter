import logging
import time
import uuid
from typing import Optional, Dict, Any, List

from ErisPulse.Core.Bases import BaseConverter
from .proto import ws_pb2 as ws_pb2


class YunhuUserConverter(BaseConverter):

    def __init__(self):
        super().__init__(platform="yunhu_user")

    def convert(self, ws_event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        将云湖 WebSocket 事件转换为 OneBot12 标准格式

        :param ws_event: 云湖 WebSocket 原始事件
        :return: OneBot12 标准事件，如果不支持的事件类型则返回 None
        """
        if not isinstance(ws_event, dict):
            return None

        info = ws_event.get("info", {})
        cmd = info.get("cmd", "")

        # 根据命令类型分发处理
        if cmd == "push_message":
            return self._convert_message(ws_event)
        elif cmd == "blocked_message":
            return self._convert_blocked_notice(ws_event)
        elif cmd == "edit_message":
            return self._convert_edit_notice(ws_event)
        elif cmd == "file_send_message":
            return self._convert_file_send_message(ws_event)
        elif cmd in ("bot_board_message", "bot_board_message_dismiss"):
            return self._convert_bot_board_message(ws_event)
        elif cmd == "invite_apply":
            return self._convert_invite_apply(ws_event)
        elif cmd.startswith("live_"):
            return self._convert_live_message(ws_event)
        elif cmd == "risk_warning":
            return self._convert_risk_warning(ws_event)
        elif cmd == "group_live_invite_add":
            return self._convert_group_live_invite(ws_event)
        elif cmd in ("new", "bye", "offer", "answer", "candidate", "leave", "keepalive"):
            return self._convert_signal_message(ws_event)
        # 暂时注释掉流式消息处理（stream_message），因为频繁发送造成困扰
        # elif cmd == "stream_message":
        #     return self._convert_stream_message(ws_event)
        # draft_input 暂不处理（非必要功能）
        else:
            # 不支持的事件类型
            return None
    
    def _convert_message(self, ws_event: Dict[str, Any]) -> Dict[str, Any]:
        """
        转换推送消息事件为 OneBot12 message 事件
        
        :param ws_event: push_message 事件
        :return: OneBot12 message 事件
        """
        data = ws_event.get("data", {})
        msg = data.get("msg", {})
        
        # 提取基本信息
        chat_type = msg.get("chat_type", 1)  # 1=user, 2=group, 3=bot
        chat_id = msg.get("chat_id", "")
        content_type = msg.get("content_type", 1)
        content = msg.get("content", {})
        sender = msg.get("sender", {})
        
        # 时间戳转换（毫秒转秒）
        timestamp = int(int(msg.get("timestamp", time.time() * 1000)) / 1000)
        
        # 转换 detail_type
        detail_type = self._map_chat_type(chat_type)
        
        # 构建消息段
        message_segments = self._convert_content_to_segments(content, content_type, msg)
        alt_message = self._build_alt_message(message_segments)
        
        # 提取发送者信息
        user_id = sender.get("chat_id", "")
        user_nickname = sender.get("name", "")
        
        # 构建 OneBot12 事件（time 取消息自身时间戳，秒级）
        ob12_event = {
            "id": self._generate_event_id(msg),
            "time": timestamp,
            "type": "message",
            "detail_type": detail_type,
            "platform": "yunhu_user",
            "self": {
                "platform": "yunhu_user",
                "user_id": ""  # 由适配器填充为当前登录用户ID
            },
            "message": message_segments,
            "alt_message": alt_message,
            "user_id": user_id,
            "user_nickname": user_nickname,
            "yunhu_user_raw": ws_event,
            "yunhu_user_raw_type": "push_message"
        }
        
        # 群聊消息添加 group_id
        if detail_type == "group":
            ob12_event["group_id"] = chat_id
        elif detail_type == "bot":
            ob12_event["bot_id"] = chat_id
        
        # 消息ID始终存在（缺失时空串兜底）
        ob12_event["message_id"] = str(msg.get("msg_id", "") or "")

        return ob12_event
    
    def _convert_edit_notice(self, ws_event: Dict[str, Any]) -> Dict[str, Any]:
        """
        转换编辑消息事件为 OneBot12 notice 事件
        
        :param ws_event: edit_message 事件
        :return: OneBot12 notice 事件
        """
        data = ws_event.get("data", {})
        msg = data.get("msg", {})
        
        # 提取基本信息
        message_id = msg.get("msg_id", "")
        chat_type = msg.get("chat_type", 1)
        chat_id = msg.get("chat_id", "")
        sender = msg.get("sender", {})
        
        # 提取编辑者信息
        user_id = sender.get("chat_id", "")
        user_nickname = sender.get("name", "")
        
        # 编辑时间
        edit_time = int(int(msg.get("edit_time", time.time() * 1000)) / 1000)
        
        # 转换 detail_type
        detail_type = self._map_chat_type(chat_type)
        
        # 构建 OneBot12 事件（编辑事件 id 加前缀，避免与原消息事件去重冲突）
        ob12_event = {
            "id": f"edit:{message_id}" if message_id else self._generate_event_id(ws_event),
            "time": int(time.time()),
            "type": "notice",
            "detail_type": "message_edit",
            "platform": "yunhu_user",
            "self": {
                "platform": "yunhu_user",
                "user_id": ""  # 由适配器填充
            },
            "message_id": message_id,
            "user_id": user_id,
            "user_nickname": user_nickname,
            "edit_time": edit_time,
            "yunhu_user_raw": ws_event,
            "yunhu_user_raw_type": "edit_message"
        }
        
        # 添加位置信息
        if detail_type == "group":
            ob12_event["group_id"] = chat_id
        elif detail_type == "bot":
            ob12_event["bot_id"] = chat_id
        
        return ob12_event
    
    def _convert_recall_notice(self, ws_event: Dict[str, Any]) -> Dict[str, Any]:
        """
        转换撤回消息事件为 OneBot12 notice 事件
        
        :param ws_event: recall_msg 事件
        :return: OneBot12 notice 事件
        """
        data = ws_event.get("data", {})
        msg = data.get("msg", {})
        
        # 提取基本信息
        message_id = msg.get("msg_id", "")
        chat_type = msg.get("chat_type", 1)
        chat_id = msg.get("chat_id", "")
        sender = msg.get("sender", {})
        
        # 提取撤回者信息
        user_id = sender.get("chat_id", "")
        user_nickname = sender.get("name", "")
        
        # 撤回时间
        delete_time = int(int(msg.get("delete_time", time.time() * 1000)) / 1000)
        
        # 转换 detail_type
        detail_type = self._map_chat_type(chat_type)
        
        # 构建 OneBot12 事件
        ob12_event = {
            "id": self._generate_event_id(ws_event),
            "time": int(time.time()),
            "type": "notice",
            "detail_type": "message_delete",
            "platform": "yunhu_user",
            "self": {
                "platform": "yunhu_user",
                "user_id": ""  # 由适配器填充
            },
            "message_id": message_id,
            "user_id": user_id,
            "user_nickname": user_nickname,
            "delete_time": delete_time,
            "yunhu_user_raw": ws_event,
            "yunhu_user_raw_type": "recall_msg"
        }
        
        # 添加位置信息
        if detail_type == "group":
            ob12_event["group_id"] = chat_id
        elif detail_type == "bot":
            ob12_event["bot_id"] = chat_id
        
        return ob12_event
    
    def _convert_content_to_segments(
        self, 
        content: Dict[str, Any], 
        content_type: int,
        msg: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        将云湖消息内容转换为 OneBot12 消息段
        
        :param content: 云湖消息内容
        :param content_type: 内容类型
        :param msg: 完整消息对象
        :return: OneBot12 消息段列表
        """
        segments = []
        
        # 文本消息
        if content_type == 1:
            text = content.get("text", "")
            if text:
                segments.append({"type": "text", "data": {"text": text}})
        
        # 图片消息
        elif content_type == 2:
            image_url = content.get("image_url", "")
            if image_url:
                segments.append({"type": "image", "data": {"file_id": image_url}})
        
        # Markdown 消息
        elif content_type == 3:
            markdown = content.get("text", "")
            if markdown:
                segments.append({"type": "text", "data": {"text": markdown}})
        
        # 文件消息
        elif content_type == 4:
            file_url = content.get("file_url", "")
            file_name = content.get("file_name", "")
            file_size = content.get("file_size", 0)
            if file_url:
                segments.append({
                    "type": "file",
                    "data": {
                        "file_id": file_url,
                        "file_name": file_name,
                        "file_size": file_size
                    }
                })
        
        # 表单消息
        elif content_type == 5:
            form = content.get("form", "")
            if form:
                segments.append({
                    "type": "yunhu_user_form",
                    "data": {"form": form}
                })
        
        # 文章消息
        elif content_type == 6:
            post_id = content.get("post_id", "")
            post_title = content.get("post_title", "")
            post_content = content.get("post_content", "")
            if post_id:
                segments.append({
                    "type": "yunhu_user_post",
                    "data": {
                        "post_id": post_id,
                        "post_title": post_title,
                        "post_content": post_content
                    }
                })
        
        # 表情/贴纸消息
        elif content_type == 7:
            sticker_url = content.get("sticker_url", "")
            if sticker_url:
                segments.append({
                    "type": "yunhu_user_sticker",
                    "data": {"file_id": sticker_url}
                })
        
        # HTML 消息
        elif content_type == 8:
            html = content.get("text", "")
            if html:
                segments.append({"type": "text", "data": {"text": html}})
        
        # 系统提示消息
        elif content_type == 9:
            tip = content.get("tip", "")
            if tip:
                segments.append({"type": "text", "data": {"text": tip}})

        # 视频消息
        elif content_type == 10:
            video_url = content.get("video_url", "")
            if video_url:
                segments.append({
                    "type": "video",
                    "data": {
                        "file_id": video_url,
                        "duration": content.get("video_duration", 0),
                    }
                })

        # 语音消息
        elif content_type == 11:
            audio_url = content.get("audio_url", "")
            audio_time = content.get("audio_time", 0)
            if audio_url:
                segments.append({
                    "type": "audio",
                    "data": {
                        "file_id": audio_url,
                        "duration": audio_time
                    }
                })

        # 音视频通话消息
        elif content_type in (12, 13):
            segments.append({
                "type": "yunhu_user_live",
                "data": {
                    "content_type": content_type,
                    "live_type": content.get("call_text", ""),
                    "status": content.get("live_status", 0),
                    "status_text": content.get("call_status_text", ""),
                }
            })

        # A2UI 消息
        elif content_type == 14:
            a2ui_text = content.get("text", "")
            if a2ui_text:
                segments.append({
                    "type": "a2ui",
                    "data": {"a2ui": a2ui_text}
                })
        
        # 未知类型仍带视频 URL 时按视频降级（兼容历史消息）
        video_url = content.get("video_url", "")
        if video_url and not any(seg.get("type") == "video" for seg in segments):
            segments.append({
                "type": "video",
                "data": {"file_id": video_url}
            })
        
        # 处理按钮
        buttons_str = content.get("buttons", "")
        if buttons_str:
            import json
            try:
                buttons = json.loads(buttons_str) if isinstance(buttons_str, str) else buttons_str
                if buttons:
                    segments.append({
                        "type": "yunhu_user_button",
                        "data": {"buttons": buttons}
                    })
            except (json.JSONDecodeError, TypeError) as e:
                # 按钮字段非法时跳过按钮段（软降级），其余消息段不受影响
                logging.getLogger(__name__).debug(f"按钮字段解析失败(跳过按钮段): {e}")
        
        # 处理 @用户
        mentioned_id = content.get("mentioned_id", [])
        if isinstance(mentioned_id, list) and mentioned_id:
            for uid in mentioned_id:
                segments.append({
                    "type": "mention",
                    "data": {"user_id": uid}
                })
        
        # 处理回复
        quote_msg_id = msg.get("quote_msg_id", "")
        if quote_msg_id:
            segments.append({
                "type": "reply",
                "data": {"message_id": quote_msg_id}
            })
        
        return segments if segments else [{"type": "text", "data": {"text": ""}}]
    
    def _build_alt_message(self, segments: List[Dict[str, Any]]) -> str:
        """
        构建消息段的备用文本
        
        :param segments: 消息段列表
        :return: 备用文本
        """
        texts = []
        for segment in segments:
            seg_type = segment.get("type", "")
            data = segment.get("data", {})
            
            if seg_type == "text":
                texts.append(data.get("text", ""))
            elif seg_type == "image":
                texts.append("[图片]")
            elif seg_type == "audio":
                texts.append("[语音]")
            elif seg_type == "video":
                texts.append("[视频]")
            elif seg_type == "file":
                texts.append(f"[文件: {data.get('file_name', '')}]")
            elif seg_type == "mention":
                # user_id 缺失时省略该段，不输出空 "@"；join(" ") 已加分隔，不再补尾随空格
                user_id = str(data.get("user_id") or "").strip()
                if user_id:
                    texts.append(f"@{user_id}")
            elif seg_type == "a2ui":
                texts.append("[A2UI]")
            elif seg_type == "yunhu_user_live":
                texts.append("[音视频通话]")
            elif seg_type == "yunhu_user_post":
                texts.append(f"[文章: {data.get('post_title', '')}]")
        
        return " ".join(texts)
    
    def _map_chat_type(self, chat_type: int) -> str:
        """
        映射云湖 chat_type 到 OneBot12 detail_type

        chat_type=3（bot 会话）映射为 "private"（session-types 标准，
        无 "bot" 接收类型；原始 chat_type 保留在 yunhu_user_raw 中）。

        :param chat_type: 云湖 chat_type (1=user, 2=group, 3=bot)
        :return: OneBot12 detail_type
        """
        mapping = {
            1: "private",
            2: "group",
            3: "private"
        }
        return mapping.get(chat_type, "private")
    
    def _generate_event_id(self, event: Dict[str, Any]) -> str:
        """
        生成事件 ID

        :param event: 原始事件
        :return: 事件 ID
        """
        # 尝试从消息中获取 ID
        if "msg" in event.get("data", {}):
            msg = event["data"]["msg"]
            msg_id = msg.get("msg_id", "")
            if msg_id:
                return msg_id

        # 否则生成 UUID
        return str(uuid.uuid4())

    def _convert_file_send_message(self, ws_event: Dict[str, Any]) -> Dict[str, Any]:
        """
        转换超级文件分享事件为 OneBot12 notice 事件

        :param ws_event: file_send_message 事件（官方 FileSend 结构）
        :return: OneBot12 notice 事件
        """
        data = ws_event.get("data", {})

        user_id = data.get("user_id", "")
        chat_id = data.get("chat_id", "")
        chat_type = data.get("chat_type", 1)
        typ = data.get("typ", "")
        file_data = data.get("data", "")
        detail_type = self._map_chat_type(chat_type)

        ob12_event = {
            "id": self._generate_event_id(ws_event),
            "time": int(time.time()),
            "type": "notice",
            "detail_type": "yunhu_user_file_send",
            "platform": "yunhu_user",
            "self": {
                "platform": "yunhu_user",
                "user_id": ""  # 由适配器填充
            },
            "user_id": user_id,
            "user_nickname": "",
            "yunhu_user_file_send": {
                "user_id": user_id,
                "chat_id": chat_id,
                "chat_type": chat_type,
                "typ": typ,
                "data": file_data,
                "send_did": data.get("send_did", ""),
                "session_id": data.get("session_id", ""),
            },
            "yunhu_user_raw": ws_event,
            "yunhu_user_raw_type": "file_send_message",
        }

        if detail_type == "group":
            ob12_event["group_id"] = chat_id
        elif detail_type == "bot":
            ob12_event["bot_id"] = chat_id

        return ob12_event

    def _convert_bot_board_message(self, ws_event: Dict[str, Any]) -> Dict[str, Any]:
        """
        转换机器人公告设置事件为 OneBot12 notice 事件

        :param ws_event: bot_board_message 事件
        :return: OneBot12 notice 事件
        """
        data = ws_event.get("data", {})
        board = data.get("board", {})
        cmd = ws_event.get("info", {}).get("cmd", "bot_board_message")

        # 提取基本信息
        bot_id = board.get("bot_id", "")
        chat_id = board.get("chat_id", "")
        chat_type = board.get("chat_type", 1)
        content = board.get("content", "")
        content_type = board.get("content_type", 1)
        last_update_time = board.get("last_update_time", 0)
        bot_name = board.get("bot_name", "")

        # 转换 detail_type
        detail_type = self._map_chat_type(chat_type)

        # 构建 OneBot12 事件
        ob12_event = {
            "id": self._generate_event_id(ws_event),
            "time": int(time.time()),
            "type": "notice",
            "detail_type": "yunhu_user_bot_board",
            "platform": "yunhu_user",
            "self": {
                "platform": "yunhu_user",
                "user_id": ""  # 由适配器填充
            },
            "bot_id": bot_id,
            "bot_name": bot_name,
            "yunhu_user_bot_board": {
                "action": "dismiss" if cmd == "bot_board_message_dismiss" else "set",
                "bot_id": bot_id,
                "chat_id": chat_id,
                "chat_type": chat_type,
                "content": content,
                "content_type": content_type,
                "last_update_time": last_update_time
            },
            "yunhu_user_raw": ws_event,
            "yunhu_user_raw_type": cmd
        }

        # 添加位置信息
        if detail_type == "group":
            ob12_event["group_id"] = chat_id
        elif detail_type == "bot":
            ob12_event["bot_id"] = chat_id

        return ob12_event

    def _convert_blocked_notice(self, ws_event: Dict[str, Any]) -> Dict[str, Any]:
        """被封禁/拦截消息推送（cmd: blocked_message，仅含消息与会话标识）"""
        data = ws_event.get("data", {})
        msg = data.get("msg", {})
        chat_id = msg.get("chat_id", "")
        chat_type = msg.get("chat_type", 1)
        event = self._build_notice(
            ws_event,
            "yunhu_user_blocked_message",
            message_id=str(msg.get("msg_id", "") or ""),
            yunhu_user_blocked={
                "msg_id": str(msg.get("msg_id", "") or ""),
                "chat_id": chat_id,
                "chat_type": chat_type,
            },
        )
        if self._map_chat_type(chat_type) == "group":
            event["group_id"] = chat_id
        return event

    def _build_notice(self, ws_event: Dict[str, Any], detail_type: str,
                      **fields) -> Dict[str, Any]:
        """构建 notice 事件骨架（self.user_id 由适配器填充）"""
        event = {
            "id": self._generate_event_id(ws_event),
            "time": int(time.time()),
            "type": "notice",
            "detail_type": detail_type,
            "platform": "yunhu_user",
            "self": {"platform": "yunhu_user", "user_id": ""},
            "yunhu_user_raw": ws_event,
            "yunhu_user_raw_type": ws_event.get("info", {}).get("cmd", ""),
        }
        event.update(fields)
        return event

    def _convert_invite_apply(self, ws_event: Dict[str, Any]) -> Dict[str, Any]:
        """有人邀请我（cmd: invite_apply，仅状态，不含邀请人信息）"""
        return self._build_notice(ws_event, "yunhu_user_invite_apply")

    def _convert_live_message(self, ws_event: Dict[str, Any]) -> Dict[str, Any]:
        """音视频事件推送（cmd: live_*）"""
        data = ws_event.get("data", {})
        chat_id = data.get("chat_id", "")
        chat_type = data.get("chat_type", 1)
        typ = data.get("typ", "") or ws_event.get("info", {}).get("cmd", "")
        event = self._build_notice(
            ws_event,
            "yunhu_user_live",
            user_id=data.get("user_id", ""),
            yunhu_user_live={
                "room_id": data.get("room_id", ""),
                "user_id": data.get("user_id", ""),
                "chat_id": chat_id,
                "chat_type": chat_type,
                "typ": typ,
                "data": data.get("data", ""),
            },
        )
        if self._map_chat_type(chat_type) == "group":
            event["group_id"] = chat_id
        return event

    def _convert_risk_warning(self, ws_event: Dict[str, Any]) -> Dict[str, Any]:
        """风险警告（cmd: risk_warning）"""
        data = ws_event.get("data", {})
        chat_id = data.get("chat_id", "")
        chat_type = data.get("chat_type", 1)
        event = self._build_notice(
            ws_event,
            "yunhu_user_risk_warning",
            yunhu_user_risk_warning={
                "chat_id": chat_id,
                "chat_type": chat_type,
                "content": data.get("content", ""),
            },
        )
        if self._map_chat_type(chat_type) == "group":
            event["group_id"] = chat_id
        return event

    def _convert_group_live_invite(self, ws_event: Dict[str, Any]) -> Dict[str, Any]:
        """群语音邀请（cmd: group_live_invite_add）"""
        data = ws_event.get("data", {})
        chat_id = data.get("chat_id", "")
        chat_type = data.get("chat_type", 1)
        event = self._build_notice(
            ws_event,
            "yunhu_user_live_invite",
            user_id=data.get("user_id", ""),
            user_nickname=data.get("nickname", ""),
            yunhu_user_live_invite={
                "room_id": data.get("room_id", ""),
                "user_id": data.get("user_id", ""),
                "chat_id": chat_id,
                "chat_type": chat_type,
                "typ": data.get("typ", ""),
                "token": data.get("token", ""),
                "avatar_url": data.get("avatar_url", ""),
                "nickname": data.get("nickname", ""),
            },
        )
        if self._map_chat_type(chat_type) == "group":
            event["group_id"] = chat_id
        return event

    def _convert_signal_message(self, ws_event: Dict[str, Any]) -> Dict[str, Any]:
        """通用信令消息（cmd: new/bye/offer/answer/candidate/leave/keepalive）"""
        data = ws_event.get("data", {})
        return self._build_notice(
            ws_event,
            "yunhu_user_signal",
            user_id=data.get("user_id", ""),
            yunhu_user_signal={
                "cmd": ws_event.get("info", {}).get("cmd", ""),
                "user_id": data.get("user_id", ""),
                "other_id": data.get("other_id", ""),
                "info": data.get("info", ""),
                "typ": data.get("typ", ""),
            },
        )

    def _convert_stream_message(self, ws_event: Dict[str, Any]) -> Dict[str, Any]:
        """
        转换流式消息事件为 OneBot12 message 事件

        :param ws_event: stream_message 事件
        :return: OneBot12 message 事件
        """
        data = ws_event.get("data", {})
        stream_msg = data.get("msg", {})

        # 提取基本信息
        msg_id = stream_msg.get("msg_id", "")
        recv_id = stream_msg.get("recv_id", "")
        chat_id = stream_msg.get("chat_id", "")
        content = stream_msg.get("content", "")

        # 流式消息通常是私聊或群聊，这里默认为私聊
        detail_type = "private"

        # 构建消息段
        message_segments = [{"type": "text", "data": {"text": content}}]
        alt_message = content

        # 构建 OneBot12 事件
        ob12_event = {
            "id": msg_id or self._generate_event_id(ws_event),
            "time": int(time.time()),
            "type": "message",
            "detail_type": detail_type,
            "platform": "yunhu_user",
            "self": {
                "platform": "yunhu_user",
                "user_id": ""  # 由适配器填充
            },
            "message": message_segments,
            "alt_message": alt_message,
            "user_id": recv_id,
            "user_nickname": "",
            "yunhu_user_raw": ws_event,
            "yunhu_user_raw_type": "stream_message"
        }

        # 如果有 chat_id，可能是群聊
        if chat_id:
            ob12_event["chat_id"] = chat_id

        if msg_id:
            ob12_event["message_id"] = msg_id

        return ob12_event