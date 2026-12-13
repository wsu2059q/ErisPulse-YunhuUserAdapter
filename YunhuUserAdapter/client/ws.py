import asyncio
import json
import logging
import uuid
from typing import Optional, Dict, Any, AsyncIterator
from google.protobuf import json_format
from ..proto import ws_pb2

from ErisPulse.Core import client
from ErisPulse.Core.Bases.websocket import WSMessage


class YunhuWSClient:
    WS_URL = "wss://chat-ws-go.jwzhd.com/ws"

    # ==================== 行为参数（集中定义） ====================
    # 心跳发送间隔（秒）：connect 的 ws_connect heartbeat 与 _heartbeat_loop 周期
    HEARTBEAT_INTERVAL = 30
    # 接收默认超时（秒）：构造参数 timeout 的默认值，超时后继续等待下一帧
    DEFAULT_RECEIVE_TIMEOUT = 70

    def __init__(self, token: str, user_id: str,
                 platform: str = "windows", device_id: Optional[str] = None,
                 timeout: int = DEFAULT_RECEIVE_TIMEOUT, decode: bool = True,
                 mode: str = "black", blacklist: list = None):
        self.token = token
        self.user_id = user_id
        self.platform = platform
        self.device_id = device_id or uuid.uuid4().hex
        self.timeout = int(timeout) if timeout is not None else self.DEFAULT_RECEIVE_TIMEOUT
        self.decode = decode
        self.mode = mode
        self.filter_list = blacklist or []

        self.ws = None
        self._running = False
        self._logger = logging.getLogger(__name__)

    async def connect(self) -> AsyncIterator[Dict[str, Any]]:
        """连接并登录 WS，逐帧产出解码事件（或原始字节）

        断线/错误帧/处理异常时留痕并结束迭代，由调用方决定重连；
        退出时取消心跳并关闭连接（best-effort）。日志不打印 token 与原始帧。
        """
        self._running = True
        login_data = {
            "seq": uuid.uuid4().hex,
            "cmd": "login",
            "data": {
                "userId": self.user_id,
                "token": self.token,
                "platform": self.platform,
                "deviceId": self.device_id
            }
        }

        try:
            ws = await client.ws_connect(self.WS_URL, heartbeat=self.HEARTBEAT_INTERVAL)
            self.ws = ws

            await ws.send_text(json.dumps(login_data))

            heartbeat_task = asyncio.create_task(self._heartbeat_loop(ws))

            try:
                while self._running:
                    try:
                        msg = await asyncio.wait_for(
                            ws.receive(), timeout=self.timeout
                        )

                        if not self._running:
                            break

                        if msg.type == WSMessage.CLOSE:
                            if self._running:
                                self._logger.info(f"用户 {self.user_id} WebSocket 连接关闭")
                            break
                        elif msg.type == WSMessage.ERROR:
                            if self._running:
                                self._logger.warning(f"用户 {self.user_id} WebSocket 错误帧")
                            break

                        raw_data = msg.data

                        if msg.type == WSMessage.TEXT:
                            raw_data = raw_data.encode("utf-8") if isinstance(raw_data, str) else raw_data

                        event = self._parse_message(raw_data)

                        if self._should_filter(event):
                            continue

                        if self.decode and event:
                            yield event
                        elif not self.decode:
                            yield raw_data

                    except asyncio.TimeoutError:
                        if not self._running:
                            break
                        continue
                    except Exception as e:
                        if self._running:
                            self._logger.warning(f"用户 {self.user_id} WebSocket 消息处理错误: {e}")
                        break
            finally:
                heartbeat_task.cancel()
                try:
                    await heartbeat_task
                except asyncio.CancelledError:
                    # 退出时心跳任务按预期取消
                    self._logger.debug(f"用户 {self.user_id} 心跳任务已取消")

        except Exception as e:
            self._logger.warning(f"用户 {self.user_id} WebSocket 连接错误: {e}")
        finally:
            if self.ws:
                try:
                    if not self.ws.closed:
                        await self.ws.close()
                except Exception as e:
                    # 关闭期连接释放属 best-effort 清理
                    self._logger.debug(f"用户 {self.user_id} 关闭 WebSocket 失败(忽略): {e}")
            self.ws = None
            self._running = False

    async def _heartbeat_loop(self, ws):
        """周期发送 heartbeat 帧；取消或发送失败时留痕退出"""
        while self._running:
            try:
                heartbeat_data = {
                    "seq": uuid.uuid4().hex,
                    "cmd": "heartbeat",
                    "data": {}
                }
                await ws.send_text(json.dumps(heartbeat_data))
                await asyncio.sleep(self.HEARTBEAT_INTERVAL)
            except asyncio.CancelledError:
                self._logger.debug(f"用户 {self.user_id} 心跳循环收到取消信号，退出")
                break
            except Exception as e:
                if self._running:
                    self._logger.warning(f"用户 {self.user_id} 心跳发送错误: {e}")
                break

    def _parse_message(self, message: bytes) -> Optional[Dict[str, Any]]:
        """解析 protobuf 帧为事件字典；坏帧 debug 留痕并返回 None（不打印帧内容）"""
        cmd_map = {
            "push_message": ws_pb2.push_message,
            "blocked_message": ws_pb2.push_message,
            "edit_message": ws_pb2.edit_message,
            "file_send_message": ws_pb2.file_send_message,
            "bot_board_message": ws_pb2.bot_board_message,
            "bot_board_message_dismiss": ws_pb2.bot_board_message,
            "stream_message": ws_pb2.stream_message,
            "draft_input": ws_pb2.draft_input,
            "invite_apply": ws_pb2.invite_apply,
            "risk_warning": ws_pb2.risk_warning,
            "group_live_invite_add": ws_pb2.group_live_invite_add,
            "new": ws_pb2.common_message,
            "bye": ws_pb2.common_message,
            "offer": ws_pb2.common_message,
            "answer": ws_pb2.common_message,
            "candidate": ws_pb2.common_message,
            "leave": ws_pb2.common_message,
            "keepalive": ws_pb2.common_message,
        }

        try:
            msg_temp = ws_pb2.heartbeat_ack()
            msg_temp.ParseFromString(message)

            cmd = msg_temp.info.cmd
            if self._should_filter_by_cmd(cmd):
                return None

            if cmd == "heartbeat_ack":
                return json_format.MessageToDict(msg_temp, preserving_proto_field_name=True)
            elif cmd.startswith("live_"):
                msg_data = ws_pb2.live_message()
                msg_data.ParseFromString(message)
                return json_format.MessageToDict(msg_data, preserving_proto_field_name=True)
            elif cmd in cmd_map:
                msg_class = cmd_map[cmd]
                msg_data = msg_class()
                msg_data.ParseFromString(message)
                return json_format.MessageToDict(msg_data, preserving_proto_field_name=True)
            else:
                return None

        except Exception as e:
            self._logger.debug(f"用户 {self.user_id} Protobuf 解析错误(帧跳过): {e}")
            return None

    def _should_filter_by_cmd(self, cmd: str) -> bool:
        if self.mode == "black":
            return cmd in self.filter_list
        elif self.mode == "white":
            return cmd not in self.filter_list
        return False

    def _should_filter(self, event: Optional[Dict[str, Any]]) -> bool:
        if not event:
            return True

        cmd = event.get("info", {}).get("cmd", "")

        if self.mode == "black":
            return cmd in self.filter_list
        elif self.mode == "white":
            return cmd not in self.filter_list

        return False

    async def close(self):
        """停止迭代并关闭连接（best-effort，失败 debug 留痕）"""
        self._running = False
        if self.ws:
            try:
                if not self.ws.closed:
                    await self.ws.close()
            except Exception as e:
                # 关闭期连接释放属 best-effort 清理
                self._logger.debug(f"用户 {self.user_id} 关闭 WebSocket 失败(忽略): {e}")
            self.ws = None
