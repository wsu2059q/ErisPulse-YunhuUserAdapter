import asyncio
import inspect
import time
import uuid
from typing import Dict, Any, Optional
from dataclasses import dataclass, field

from ErisPulse import sdk
from ErisPulse.Core.Bases import BaseConfig, BaseI18n, BotAccountConfig, I18nKey

from .client.http import YunhuHTTPClient
from .client.ws import YunhuWSClient
from .Send import Send
from .utils.constants import CHAT_TYPE_MAP
from .utils.response_formatter import ResponseFormatter

try:
    from ErisPulse.runtime.tasks import spawn_background
except ImportError:  # pragma: no cover
    spawn_background = None

__version__ = "4.7.0"

# 软依赖的框架最低版本（运行时检测，仅提示不强制）
MIN_FRAMEWORK_VERSION = (2, 7, 1)

# 响应日志脱敏：以下字段值在日志中替换为 ***（递归处理 dict/list）
REDACTED_PLACEHOLDER = "***"
_SENSITIVE_RESPONSE_KEYS = frozenset({"token", "secret", "password"})


def _redact_sensitive_fields(value: Any) -> Any:
    """递归掩码响应中的 token/secret/password 字段值

    :param value: 登录/用户信息等响应对象（dict/list/标量）
    :return: 脱敏副本（敏感字段值替换为 ``***``），原对象不被修改
    """
    if isinstance(value, dict):
        return {
            key: (
                REDACTED_PLACEHOLDER
                if key.lower() in _SENSITIVE_RESPONSE_KEYS and item
                else _redact_sensitive_fields(item)
            )
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_redact_sensitive_fields(item) for item in value]
    return value


@dataclass
class YunhuUserAccountConfig(BotAccountConfig):
    """云湖用户账户配置

    登录凭据二选一：token 优先；未配置 token 时使用 email + password。
    字段名与默认值为已发布契约，不得改名或改语义。
    """

    email: str = field(
        default="",
        metadata={
            "description": {"i18n": "YunhuUserAdapter.email", "default": "登录邮箱（与 token 二选一）"},
            "required": False,
            "ui": {
                "widget": "text",
                "group": "basic",
                "order": 1,
                "disabled_if": {"field": "token", "op": "truthy"},
            },
        },
    )
    password: str = field(
        default="",
        metadata={
            "description": {"i18n": "YunhuUserAdapter.password", "default": "登录密码（与 token 二选一）"},
            "required": False,
            "secret": True,
            "ui": {
                "widget": "password",
                "group": "basic",
                "order": 2,
                "disabled_if": {"field": "token", "op": "truthy"},
            },
        },
    )
    token: str = field(
        default="",
        metadata={
            "description": {"i18n": "YunhuUserAdapter.token", "default": "直接登录 token（与邮箱密码二选一，配置后优先使用）"},
            "required": False,
            "secret": True,
            "ui": {"widget": "password", "group": "basic", "order": 3},
        },
    )
    platform: str = field(
        default="windows",
        metadata={
            "description": {"i18n": "YunhuUserAdapter.platform", "default": "登录平台"},
            "ui": {
                "widget": "select",
                "group": "connection",
                "order": 4,
                "options": [
                    {"label": "Windows", "value": "windows"},
                    {"label": "macOS", "value": "macos"},
                    {"label": "Linux", "value": "linux"},
                    {"label": "Android", "value": "android"},
                    {"label": "iOS", "value": "ios"},
                    {"label": "Fuchsia", "value": "fuchsia"},
                    {"label": "Web", "value": "Web"},
                ],
            },
        },
    )
    device_id: str = field(
        default="",
        metadata={
            "description": {"i18n": "YunhuUserAdapter.device_id", "default": "设备ID（留空自动生成）"},
            "ui": {"widget": "text", "group": "connection", "order": 5},
        },
    )
    poll_friend_requests: bool = field(
        default=True,
        metadata={
            "description": {"i18n": "YunhuUserAdapter.poll_friend_requests", "default": "轮询好友申请（云湖用户端不推送申请事件）"},
            "ui": {"widget": "switch", "group": "connection", "order": 6},
        },
    )
    poll_interval: int = field(
        default=60,
        metadata={
            "description": {"i18n": "YunhuUserAdapter.poll_interval", "default": "好友申请轮询间隔（秒）"},
            "ui": {"widget": "number", "group": "connection", "order": 7},
        },
    )


@dataclass
class YunhuUserAdapterConfig(BaseConfig):
    """云湖用户适配器全局配置

    字段名与默认值为已发布契约，不得改名或改语义。
    """

    ws_reconnect_interval: int = field(
        default=30,
        metadata={
            "description": {"i18n": "YunhuUserAdapter.ws_reconnect_interval", "default": "WebSocket 重连间隔（秒）"},
            "ui": {"widget": "number", "group": "connection", "order": 1},
        },
    )
    ws_timeout: int = field(
        default=70,
        metadata={
            "description": {"i18n": "YunhuUserAdapter.ws_timeout", "default": "WebSocket 超时时间（秒）"},
            "ui": {"widget": "number", "group": "connection", "order": 2},
        },
    )


class YunhuUserAdapter(sdk.BaseAdapter):
    """
    云湖用户账户驱动适配器

    支持通过邮箱密码或直接配置 token 登录用户账户，使用 WebSocket 接收消息事件
    """

    min_sdk_version = "2.7.1"

    _platform = "yunhu_user"
    AccountConfigClass = YunhuUserAccountConfig
    ConfigClass = YunhuUserAdapterConfig

    # ==================== 行为参数（集中定义） ====================
    # WS 断线最大重试次数：_ws_listener 重试上限，耗尽后退出监听
    WS_MAX_RETRIES = 3
    # WS 重连间隔默认值（秒）：_ws_listener 无配置实例时的回落值
    DEFAULT_WS_RECONNECT_INTERVAL = 30
    # WS 接收超时默认值（秒）：_ws_listener 无配置实例时的回落值
    DEFAULT_WS_TIMEOUT = 70

    class I18nClass(BaseI18n):
        """配置字段翻译键声明（键路径 YunhuUserAdapter.<字段名>，五语言）"""

        email: I18nKey = I18nKey(
            default="登录邮箱（与 token 二选一）",
            zh_CN="登录邮箱（与 token 二选一）",
            zh_TW="登入郵箱（與 token 二選一）",
            en="Login email (alternative to token)",
            ja="ログインメール（token と二者択一）",
            ru="Email для входа (альтернатива токену)",
        )
        password: I18nKey = I18nKey(
            default="登录密码（与 token 二选一）",
            zh_CN="登录密码（与 token 二选一）",
            zh_TW="登入密碼（與 token 二選一）",
            en="Login password (alternative to token)",
            ja="ログインパスワード（token と二者択一）",
            ru="Пароль для входа (альтернатива токену)",
        )
        token: I18nKey = I18nKey(
            default="直接登录 token（与邮箱密码二选一，配置后优先使用）",
            zh_CN="直接登录 token（与邮箱密码二选一，配置后优先使用）",
            zh_TW="直接登入 token（與郵箱密碼二選一，設定後優先使用）",
            en="Direct login token (alternative to email/password; takes precedence when set)",
            ja="直接ログイントークン（メール・パスワードと二者択一、設定時は優先）",
            ru="Токен прямого входа (альтернатива email/паролю; при наличии используется первым)",
        )
        platform: I18nKey = I18nKey(
            default="登录平台",
            zh_CN="登录平台",
            zh_TW="登入平台",
            en="Login platform",
            ja="ログインプラットフォーム",
            ru="Платформа входа",
        )
        device_id: I18nKey = I18nKey(
            default="设备ID（留空自动生成）",
            zh_CN="设备ID（留空自动生成）",
            zh_TW="裝置 ID（留空自動產生）",
            en="Device ID (auto-generated when empty)",
            ja="デバイス ID（空欄時は自動生成）",
            ru="ID устройства (при пустом значении генерируется автоматически)",
        )
        poll_friend_requests: I18nKey = I18nKey(
            default="轮询好友申请（云湖用户端不推送申请事件）",
            zh_CN="轮询好友申请（云湖用户端不推送申请事件）",
            zh_TW="輪詢好友申請（雲湖用戶端不推送申請事件）",
            en="Poll friend requests (Yunhu user client does not push request events)",
            ja="友達申請をポーリング（雲湖ユーザー側は申請イベントをプッシュしない）",
            ru="Опрос заявок в друзья (пользовательский клиент Yunhu не отправляет события заявок)",
        )
        poll_interval: I18nKey = I18nKey(
            default="好友申请轮询间隔（秒）",
            zh_CN="好友申请轮询间隔（秒）",
            zh_TW="好友申請輪詢間隔（秒）",
            en="Friend request polling interval (seconds)",
            ja="友達申請ポーリング間隔（秒）",
            ru="Интервал опроса заявок в друзья (секунды)",
        )
        ws_reconnect_interval: I18nKey = I18nKey(
            default="WebSocket 重连间隔（秒）",
            zh_CN="WebSocket 重连间隔（秒）",
            zh_TW="WebSocket 重連間隔（秒）",
            en="WebSocket reconnect interval (seconds)",
            ja="WebSocket 再接続間隔（秒）",
            ru="Интервал переподключения WebSocket (секунды)",
        )
        ws_timeout: I18nKey = I18nKey(
            default="WebSocket 超时时间（秒）",
            zh_CN="WebSocket 超时时间（秒）",
            zh_TW="WebSocket 逾時時間（秒）",
            en="WebSocket timeout (seconds)",
            ja="WebSocket タイムアウト（秒）",
            ru="Таймаут WebSocket (секунды)",
        )

    Send = Send

    # ==================== Api DSL（用户API，protobuf over HTTP） ====================

    class Api(sdk.BaseAdapter.Api):
        """云湖用户 API 动作实现（基于 full.proto / v1 端点）

        {!--< tips >!--}
        1. chat_type 取值：1=user 2=group 3=bot（详见 utils/constants.py CHAT_TYPE_MAP）
        2. delete_message 等消息操作需要 chat_id + chat_type 上下文
        3. 更多用户API（通讯录/会话/群管理/好友申请等）直接调用 YunhuHTTPClient 方法
        {!--< /tips >!--}
        """

        # 说明：get_user / friend_apply / create_group 等以平台动作名为标准 Api 方法名，
        # 属历史遗留的扩展入口，为兼容保留；新代码应走 Api.call("yunhu_user.xxx")。

        @property
        def _http(self):
            account_name = self._adapter._resolve_account(self._account_id)[0]
            http_client = self._adapter._http_clients.get(account_name)
            if http_client is None:
                raise RuntimeError(f"账户 {account_name} 的 HTTP 客户端未初始化（未登录？）")
            return http_client

        async def _wrap_platform(self, coro) -> dict:
            """统一包装平台原始响应：成功 data 放原始数据；平台失败 34100；异常按网络/平台分类"""
            try:
                raw = await coro
            except Exception as e:
                self._adapter.logger.warning(
                    f"账户 {self._account_id or 'default'} API 调用异常: {e}"
                )
                return ResponseFormatter.error(e)
            if not isinstance(raw, dict):
                return self._adapter.make_error(retcode=34100, message="平台响应格式异常", raw=None)
            status = raw.get("status")
            if isinstance(status, dict):
                code, msg = status.get("code"), str(status.get("msg") or "")
            elif "code" in raw:
                code, msg = raw.get("code"), str(raw.get("msg") or "")
            else:
                code, msg = None, ""
            if code is not None and code != 1:
                return self._adapter.make_error(retcode=34100, message=msg or "平台操作失败", raw=raw)
            return self._adapter.make_response(data=raw, raw=raw)

        async def get_self_info(self) -> dict:
            from google.protobuf import json_format

            raw = await self._http.get_user_info()
            data = raw.get("data")
            data_dict = json_format.MessageToDict(data, preserving_proto_field_name=True) if data else {}
            user_id = str(data_dict.get("user_id", "") or data_dict.get("id", ""))
            return self._adapter.make_response(
                data={
                    "user_id": user_id,
                    "user_name": data_dict.get("nickname", ""),
                    "user_displayname": data_dict.get("nickname", ""),
                    "user_avatar": data_dict.get("avatar_url", ""),
                },
                raw=data_dict,
            )

        async def get_user(self, user_id: str) -> dict:
            """获取用户详细信息（POST /user/get-user）"""
            raw = await self._http.get_user(user_id)
            return self._adapter.make_response(data=raw, raw=raw if isinstance(raw, dict) else None)

        async def get_user_info(self, user_id: str) -> dict:
            """获取用户信息（标准动作，归一化 user_id/user_name/user_displayname/user_remark）"""
            raw = await self._http.get_user(user_id)
            status = raw.get("status") or {}
            if status.get("code") != 1:
                retcode = 10002 if status.get("code") == 4402 else 34100
                return self._adapter.make_error(
                    retcode=retcode,
                    message=str(status.get("msg") or "获取用户信息失败"),
                    raw=raw,
                )
            d = raw.get("data") or {}
            remark_info = d.get("remark_info") or {}
            return self._adapter.make_response(
                data={
                    "user_id": str(d.get("id", "")),
                    "user_name": d.get("name", ""),
                    "user_displayname": d.get("name", ""),
                    "user_remark": remark_info.get("remark_name", ""),
                    "user_avatar": d.get("avatar_url", ""),
                },
                raw=raw,
            )

        async def get_friend_list(self) -> dict:
            """获取好友列表（标准动作，来源通讯录 chat_type=1）"""
            raw = await self._http.friend_address_book()
            status = raw.get("status") or {}
            if status.get("code") != 1:
                return self._adapter.make_error(
                    retcode=34100, message=str(status.get("msg") or "获取通讯录失败"), raw=raw
                )
            friends = []
            for group in raw.get("data") or []:
                if not isinstance(group, dict):
                    continue
                if int(group.get("chat_type") or 1) != 1:
                    continue
                for item in group.get("data") or []:
                    if not isinstance(item, dict):
                        continue
                    name = item.get("name", "")
                    friends.append(
                        {
                            "user_id": str(item.get("chat_id", "")),
                            "user_name": name,
                            "user_displayname": name,
                            "user_remark": item.get("remark", ""),
                            "user_avatar": item.get("avatar_url", ""),
                        }
                    )
            return self._adapter.make_response(data=friends, raw=raw)

        async def edit_nickname(self, nickname: str) -> dict:
            return await self._wrap_platform(self._http.edit_nickname(nickname))

        async def edit_avatar(self, avatar_url: str) -> dict:
            return await self._wrap_platform(self._http.edit_avatar(avatar_url))

        async def get_friend_address_book(self, md5: str = "") -> dict:
            """获取通讯录"""
            return await self._wrap_platform(self._http.friend_address_book(md5))

        async def get_friend_requests(self) -> dict:
            """获取好友/加群申请列表"""
            return await self._wrap_platform(self._http.friend_request_list())

        async def friend_apply(self, user_id: str, description: str = "",
                               chat_type: int = 1) -> dict:
            return await self._wrap_platform(
                self._http.friend_apply(user_id, description, chat_type)
            )

        async def friend_agree_apply(self, user_id: str, description: str = "") -> dict:
            return await self._wrap_platform(self._http.friend_agree_apply(user_id, description))

        async def friend_ignore_apply(self, user_id: str) -> dict:
            return await self._wrap_platform(self._http.friend_ignore_apply(user_id))

        async def friend_delete(self, user_id: str, chat_type: int = 1) -> dict:
            return await self._wrap_platform(self._http.friend_delete(user_id, chat_type))

        async def friend_handle_apply(self, request_id: str, agree: int = 1) -> dict:
            """处理好友申请（agree: 1-通过 2-拒绝 3-过期 4-已解散）"""
            return await self._wrap_platform(self._http.friend_handle_apply(request_id, agree))

        async def friend_ignore_apply_by_id(self, request_id: str) -> dict:
            """按平台申请 ID 忽略好友申请"""
            return await self._wrap_platform(self._http.friend_ignore_apply_by_id(request_id))

        async def friend_delete_request(self, request_id: str) -> dict:
            return await self._wrap_platform(self._http.friend_delete_request(request_id))

        async def friend_no_notify(self, chat_id: str, no_notify: int = 1) -> dict:
            return await self._wrap_platform(self._http.friend_no_notify(chat_id, no_notify))

        async def get_group_info(self, group_id: str) -> dict:
            """获取群信息（标准动作，归一化群资料字段）"""
            raw = await self._http.group_info(group_id)
            status = raw.get("status") or {}
            if status.get("code") != 1:
                retcode = 10002 if status.get("code") == 4403 else 34100
                return self._adapter.make_error(
                    retcode=retcode,
                    message=str(status.get("msg") or "获取群信息失败"),
                    raw=raw,
                )
            g = raw.get("data") or {}
            return self._adapter.make_response(
                data={
                    "group_id": str(g.get("group_id", "")),
                    "group_name": g.get("name", ""),
                    "group_avatar": g.get("avatar_url", ""),
                    "group_introduction": g.get("introduction", ""),
                    "group_member_count": g.get("headcount", 0),
                    "group_owner": g.get("owner", ""),
                    "group_create_by": g.get("create_by", ""),
                    "msg_type_limit": g.get("limited_msg_type", ""),
                    "is_gag": bool(g.get("is_gag", False)),
                    "gag_until_timestamp": g.get("gag_until_timestamp", 0),
                },
                raw=raw,
            )

        async def get_group_list(self) -> dict:
            """获取群列表（标准动作，来源通讯录 chat_type=2）"""
            raw = await self._http.friend_address_book()
            status = raw.get("status") or {}
            if status.get("code") != 1:
                return self._adapter.make_error(
                    retcode=34100, message=str(status.get("msg") or "获取通讯录失败"), raw=raw
                )
            groups = []
            for group in raw.get("data") or []:
                if not isinstance(group, dict):
                    continue
                if int(group.get("chat_type") or 0) != 2:
                    continue
                for item in group.get("data") or []:
                    if not isinstance(item, dict):
                        continue
                    groups.append(
                        {
                            "group_id": str(item.get("chat_id", "")),
                            "group_name": item.get("name", ""),
                            "group_avatar": item.get("avatar_url", ""),
                        }
                    )
            return self._adapter.make_response(data=groups, raw=raw)

        async def get_group_member_list(self, group_id: str, keywords: str = "") -> dict:
            """获取群成员列表（标准动作，归一化成员字段）"""
            raw = await self._http.group_member_list(group_id, keywords)
            status = raw.get("status") or {}
            if status.get("code") != 1:
                return self._adapter.make_error(
                    retcode=34100, message=str(status.get("msg") or "获取群成员失败"), raw=raw
                )
            members = []
            for item in raw.get("user") or []:
                if not isinstance(item, dict):
                    continue
                info = item.get("user_info") or {}
                name = info.get("name", "")
                members.append(
                    {
                        "user_id": str(info.get("user_id", "")),
                        "user_name": name,
                        "user_displayname": name,
                        "user_avatar": info.get("avatar_url", ""),
                        "is_vip": bool(info.get("is_vip", False)),
                        "is_gag": bool(item.get("is_gag", False)),
                        "gag_until_timestamp": item.get("gag_timestamp", 0),
                    }
                )
            return self._adapter.make_response(data=members, raw=raw)

        async def get_group_member_info(self, group_id: str, user_id: str) -> dict:
            """获取单个群成员信息（按 user_id 作为关键词查询并精确匹配）"""
            raw = await self._http.group_member_list(group_id, str(user_id))
            status = raw.get("status") or {}
            if status.get("code") != 1:
                return self._adapter.make_error(
                    retcode=34100, message=str(status.get("msg") or "获取群成员失败"), raw=raw
                )
            for item in raw.get("user") or []:
                if not isinstance(item, dict):
                    continue
                info = item.get("user_info") or {}
                if str(info.get("user_id", "")) == str(user_id):
                    name = info.get("name", "")
                    return self._adapter.make_response(
                        data={
                            "user_id": str(user_id),
                            "user_name": name,
                            "user_displayname": name,
                            "user_avatar": info.get("avatar_url", ""),
                            "is_vip": bool(info.get("is_vip", False)),
                            "is_gag": bool(item.get("is_gag", False)),
                        },
                        raw=raw,
                    )
            return self._adapter.make_error(
                retcode=10002, message=f"群 {group_id} 中未找到成员: {user_id}", raw=raw
            )

        async def set_group_name(self, group_id: str, group_name: str) -> dict:
            """设置群名称（/group/edit-group 为覆盖式更新，先读群资料再合并写入）"""
            raw = await self._http.group_info(group_id)
            status = raw.get("status") or {}
            if status.get("code") != 1:
                return self._adapter.make_error(
                    retcode=34100, message=str(status.get("msg") or "获取群信息失败"), raw=raw
                )
            g = raw.get("data") or {}
            return await self._wrap_platform(
                self._http.group_edit(
                    group_id,
                    name=group_name,
                    introduction=g.get("introduction", ""),
                    avatar_url=g.get("avatar_url", ""),
                    direct_join=bool(g.get("direct_join", False)),
                    history_msg=bool(g.get("history_msg", False)),
                    category_name=g.get("category_name", ""),
                    category_id=int(g.get("category_id") or 0),
                    private=bool(g.get("private", False)),
                    hide_group_members=bool(g.get("hide_group_members", False)),
                )
            )

        async def create_group(self, name: str, introduction: str = "", avatar_url: str = "") -> dict:
            return await self._wrap_platform(self._http.create_group(name, introduction, avatar_url))

        async def dismiss_group(self, group_id: str) -> dict:
            return await self._wrap_platform(self._http.dismiss_group(group_id))

        async def group_invite(self, group_id: str, user_ids: list,
                               chat_type: int = 1) -> dict:
            return await self._wrap_platform(
                self._http.group_invite(group_id, user_ids, chat_type)
            )

        async def group_remove_member(self, group_id: str, user_id: str) -> dict:
            return await self._wrap_platform(self._http.group_remove_member(group_id, user_id))

        async def group_gag_member(self, group_id: str, user_id: str, gag_time: int) -> dict:
            return await self._wrap_platform(self._http.group_gag_member(group_id, user_id, gag_time))

        async def get_group_bot_list(self, group_id: str) -> dict:
            return await self._wrap_platform(self._http.group_bot_list(group_id))

        async def group_agree_invite(self, request_id: str, agree: int = 1) -> dict:
            """同意进群申请/同意机器人进群（agree: 1-通过 2-拒绝 3-过期 4-已解散）"""
            return await self._wrap_platform(
                self._http.group_agree_invite(request_id, agree)
            )

        async def group_remove_bot(self, group_id: str, bot_id: str) -> dict:
            return await self._wrap_platform(self._http.group_remove_bot(group_id, bot_id))

        async def group_msg_type_limit(self, group_id: str, types: str) -> dict:
            """设置群消息类型限制（types 为逗号分隔的数字 ID，如 "1,2,10"；空串表示不限制）"""
            return await self._wrap_platform(
                self._http.group_msg_type_limit(group_id, types)
            )

        async def get_group_instruction_list(self, group_id: str) -> dict:
            return await self._wrap_platform(self._http.group_instruction_list(group_id))

        async def get_group_live_room(self, group_id: str) -> dict:
            return await self._wrap_platform(self._http.group_live_room(group_id))

        async def edit_group(self, group_id: str, **fields) -> dict:
            """编辑群聊信息（覆盖式更新，未传字段按默认值写入）"""
            return await self._wrap_platform(self._http.group_edit(group_id, **fields))

        async def get_conversation_list(self, md5: str = "") -> dict:
            return await self._wrap_platform(self._http.conversation_list(md5))

        async def get_message_list(
            self, chat_id: str, chat_type: int, msg_count: int = 1, msg_id: str = ""
        ) -> dict:
            return await self._wrap_platform(self._http.list_msg(chat_id, int(chat_type), msg_count, msg_id))

        async def delete_message(self, message_id: str, chat_id: str = None,
                                 chat_type: int = None) -> dict:
            """撤回消息（标准动作需额外提供 chat_id + chat_type）"""
            if chat_id is None or chat_type is None:
                return self._adapter.make_error(
                    retcode=10003,
                    message="云湖撤回消息需要 chat_id 与 chat_type（1-用户 2-群聊 3-机器人）",
                )
            return await self._wrap_platform(
                self._http.recall_msg(chat_id, int(chat_type), message_id)
            )

        async def button_report(
            self, chat_id: str, chat_type: int, msg_id: str, user_id: str, button_value: str
        ) -> dict:
            return await self._wrap_platform(
                self._http.button_report(chat_id, int(chat_type), msg_id, user_id, button_value)
            )

        async def msg_delete(self, chat_id: str, chat_type: int, message_id: str) -> dict:
            """删除消息（长按删除，区别于撤回）"""
            return await self._wrap_platform(
                self._http.msg_delete(chat_id, chat_type, message_id)
            )

        async def msg_forward(self, message_id: str, chat_type: int,
                              targets: list) -> dict:
            """转发消息（targets: [{"chatId": "...", "chatType": 1}]）"""
            return await self._wrap_platform(
                self._http.msg_forward(message_id, chat_type, targets)
            )

        async def a2ui_form_report(self, msg_id: str, chat_type: int, chat_id: str,
                                   sender_id: str, action_name: str,
                                   source_component_id: str, form_context: dict,
                                   interaction_json: str = "") -> dict:
            return await self._wrap_platform(
                self._http.a2ui_form_report(
                    msg_id, chat_type, chat_id, sender_id, action_name,
                    source_component_id, form_context, interaction_json,
                )
            )

        async def file_download_record(self, msg_id: str, download_path: str) -> dict:
            return await self._wrap_platform(
                self._http.file_download_record(msg_id, download_path)
            )

        async def get_pic_list(self, image_id: int, chat_type: int, chat_id: str,
                               earlier_quantities: int = 10,
                               latest_quantities: int = 10) -> dict:
            """获取消息列表内的图片"""
            return await self._wrap_platform(
                self._http.pic_list_msg_by_mid_seq(
                    image_id, chat_type, chat_id, earlier_quantities, latest_quantities
                )
            )

        async def group_tag_list(self, group_id: str, size: int = 20, page: int = 1,
                                 tag: str = "") -> dict:
            return await self._wrap_platform(
                self._http.group_tag_list(group_id, size, page, tag)
            )

        async def group_tag_create(self, group_id: str, tag: str, color: str = "",
                                   desc: str = "", sort: int = 0) -> dict:
            return await self._wrap_platform(
                self._http.group_tag_create(group_id, tag, color, desc, sort)
            )

        async def group_tag_edit(self, tag_id: int, group_id: str, tag: str,
                                 color: str = "", desc: str = "", sort: int = 0) -> dict:
            return await self._wrap_platform(
                self._http.group_tag_edit(tag_id, group_id, tag, color, desc, sort)
            )

        async def group_tag_delete(self, tag_id: int) -> dict:
            return await self._wrap_platform(self._http.group_tag_delete(tag_id))

        async def group_tag_relate(self, user_id: str, tag_group_id: int) -> dict:
            return await self._wrap_platform(
                self._http.group_tag_relate(user_id, tag_group_id)
            )

        async def group_tag_relate_cancel(self, user_id: str, tag_group_id: int) -> dict:
            return await self._wrap_platform(
                self._http.group_tag_relate_cancel(user_id, tag_group_id)
            )

        async def group_tag_members(self, group_id: str, tag_id: int,
                                    size: int = 20, page: int = 1) -> dict:
            return await self._wrap_platform(
                self._http.group_tag_members(group_id, tag_id, size, page)
            )

        async def dismiss_conversation(self, chat_id: str) -> dict:
            """将对话设为已读"""
            return await self._wrap_platform(
                self._http.conversation_dismiss_notification(chat_id)
            )

        async def sort_conversation(self, user_id: str) -> dict:
            """更改对话排序"""
            return await self._wrap_platform(self._http.conversation_sort_change(user_id))

        async def remove_conversation(self, chat_id: str) -> dict:
            """删除对话"""
            return await self._wrap_platform(self._http.conversation_remove(chat_id))

        async def get_online_devices(self) -> dict:
            return await self._wrap_platform(self._http.user_clients())

        async def device_offline(self, device_id: str) -> dict:
            return await self._wrap_platform(self._http.user_device_offline(device_id))

        async def logout(self, device_id: str) -> dict:
            return await self._wrap_platform(self._http.user_logout(device_id))

        async def get_own_profile(self) -> dict:
            return await self._wrap_platform(self._http.user_get_data())

        async def save_own_profile(self, **fields) -> dict:
            return await self._wrap_platform(self._http.user_save_data(**fields))

        async def save_user_remarks(self, friend_id: str, name: str = "",
                                    phone: str = "", others=None) -> dict:
            return await self._wrap_platform(
                self._http.user_save_remarks(friend_id, name, phone, others)
            )

        async def ban_appeal(self, reason: str, user_id: str) -> dict:
            return await self._wrap_platform(self._http.user_ban_appeal(reason, user_id))

        # ==================== 标准文件动作 ====================

        async def upload_file(
            self, *, type: str, name: str, url: str | None = None,
            path: str | None = None, data: bytes | None = None,
            headers: dict | None = None, sha256: str | None = None,
        ) -> dict:
            """上传文件（标准动作；上传到七牛，file_id 为媒体 key）"""
            http_client = self._http
            try:
                if type == "data":
                    if data is None:
                        raise ValueError("type=data 时必须提供 data")
                    file_bytes = data
                elif type == "path":
                    if not path:
                        raise ValueError("type=path 时必须提供 path")
                    with open(path, "rb") as f:
                        file_bytes = f.read()
                elif type == "url":
                    if not url:
                        raise ValueError("type=url 时必须提供 url")
                    file_bytes = await http_client.download_file(url)
                    if not file_bytes:
                        raise ValueError("文件下载失败")
                else:
                    raise ValueError(f"不支持的 type: {type}")
            except Exception as e:
                return self._adapter.make_error(retcode=10003, message=f"读取文件失败: {e}")

            category = "image"
            try:
                import filetype

                kind = filetype.guess(file_bytes[:1024])
                if kind and kind.mime:
                    if kind.mime.startswith("video/"):
                        category = "video"
                    elif kind.mime.startswith("audio/"):
                        category = "audio"
                    elif not kind.mime.startswith("image/"):
                        category = "file"
            except Exception as e:
                self._adapter.logger.debug(f"filetype 探测失败(按后缀兜底): {e}")
                lower = (name or "").lower()
                if lower.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")):
                    category = "image"
                elif lower.endswith((".mp4", ".mkv", ".mov", ".avi", ".webm")):
                    category = "video"
                elif lower.endswith((".mp3", ".m4a", ".aac", ".wav", ".ogg")):
                    category = "audio"
                else:
                    category = "file"

            result = await http_client.upload_file(category, file_bytes, filename=name)
            if not result:
                return self._adapter.make_error(retcode=34100, message="文件上传失败")
            return self._adapter.make_response(
                data={"file_id": result["key"], "name": name, "file_size": len(file_bytes)},
                raw=result,
            )

        async def get_file(self, file_id: str, type: str = "url") -> dict:
            """获取文件（用户端媒体 key 无公开下载接口；仅接受 http(s) URL）"""
            value = str(file_id)
            if value.startswith(("http://", "https://")):
                return self._adapter.make_response(
                    data={"name": value.rsplit("/", 1)[-1], "url": value}
                )
            return self._adapter.make_error(
                retcode=10002,
                message="云湖用户端媒体 key 无公开下载接口，仅支持 http(s) URL",
            )

        async def get_status(self) -> dict:
            ad = self._adapter
            bots = []
            for name, user_id in ad._user_ids.items():
                bots.append({
                    "self": {"platform": ad.platform, "user_id": user_id, "account_id": name},
                    "online": name in ad._ws_tasks,
                })
            return ad.make_response(data={"good": any(b["online"] for b in bots), "bots": bots})

        async def get_version(self) -> dict:
            from . import __version__

            return self._adapter.make_response(
                data={"impl": "ErisPulse-YunhuUserAdapter", "version": __version__, "onebot_version": "12"}
            )

        async def get_supported_actions(self) -> dict:
            actions = {
                "get_self_info", "get_user_info", "get_user", "edit_nickname", "edit_avatar",
                "get_friend_address_book", "get_friend_requests", "get_friend_list",
                "friend_apply", "friend_agree_apply", "friend_ignore_apply",
                "friend_delete", "friend_handle_apply", "friend_delete_request",
                "get_group_info", "get_group_list", "get_group_member_info",
                "get_group_member_list", "set_group_name",
                "create_group", "dismiss_group", "edit_group",
                "group_invite", "group_remove_member", "group_gag_member",
                "group_remove_bot", "group_agree_invite", "group_msg_type_limit",
                "get_group_bot_list", "get_group_instruction_list", "get_group_live_room",
                "get_conversation_list", "get_message_list", "delete_message",
                "msg_delete", "msg_forward", "a2ui_form_report", "get_pic_list",
                "button_report", "group_tag_list", "group_tag_create", "group_tag_edit",
                "group_tag_delete", "group_tag_relate", "group_tag_relate_cancel",
                "group_tag_members",
                "get_online_devices", "device_offline", "logout",
                "upload_file", "get_file",
                "get_status", "get_version", "get_supported_actions",
            }
            return self._adapter.make_response(data=sorted(actions))

    # ==================== Request DSL（好友申请的同意/忽略） ====================

    class Request(sdk.BaseAdapter.Request):
        """好友申请操作（request_id 为平台申请 ID，兼容申请方 user_id）"""

        async def _do_accept(self, **kwargs) -> dict:
            return await self._adapter._handle_friend_request(
                self._request_id, True, account_id=self.request_context.get("account_id"), **kwargs
            )

        async def _do_reject(self, **kwargs) -> dict:
            return await self._adapter._handle_friend_request(
                self._request_id, False, account_id=self.request_context.get("account_id"), **kwargs
            )

    def __init__(self, sdk_instance=None):
        super().__init__(sdk_instance)

        self.adapter = sdk.adapter
        self._http_clients: Dict[str, YunhuHTTPClient] = {}
        self._ws_clients: Dict[str, YunhuWSClient] = {}
        self._ws_tasks: Dict[str, asyncio.Task] = {}
        self._poll_tasks: Dict[str, asyncio.Task] = {}
        # 好友申请快照：account_name → {user_id → 申请条目}，轮询 diff 用
        self._friend_request_seen: Dict[str, Dict[str, Dict[str, Any]]] = {}
        self._running = False
        self._user_ids: Dict[str, str] = {}
        # 当前事件所属账户名（供 Send 未显式 Using 时兜底）
        self._current_account: Optional[str] = None

        self.converter = None
        self._check_framework_version()
        self._get_logger().info(f"YunhuUserAdapter v{__version__} 已加载")

    @staticmethod
    def _parse_version(version_str: str) -> tuple:
        """解析版本号为可比较的三元组（忽略 dev/预发布后缀，如 2.8.0-dev.3 → (2, 8, 0)）"""
        parts = []
        for piece in str(version_str).split("."):
            digits = "".join(ch for ch in piece if ch.isdigit())
            parts.append(int(digits) if digits else 0)
        while len(parts) < 3:
            parts.append(0)
        return tuple(parts[:3])

    def _check_framework_version(self):
        """软依赖检测：框架版本过低时打警告（不阻断加载）"""
        try:
            from importlib.metadata import version as _pkg_version

            raw = _pkg_version("ErisPulse")
        except Exception as e:
            # 框架版本不可读时跳过检测，不阻断加载
            self._get_logger().debug(f"框架版本检测跳过(版本不可读): {e}")
            return
        try:
            if self._parse_version(raw) < MIN_FRAMEWORK_VERSION:
                self._get_logger().warning(
                    f"当前 ErisPulse 版本 {raw} 过低：YunhuUserAdapter v{__version__} 需要 >= "
                    f"{'.'.join(map(str, MIN_FRAMEWORK_VERSION))}"
                    "（spawn_background 等特性），"
                    "部分功能可能不可用，建议升级框架"
                )
        except Exception as e:
            # 版本号解析失败跳过比较，不阻断加载
            self._get_logger().debug(f"框架版本检测跳过(解析失败): {raw!r}: {e}")

    def _get_config_key(self) -> str:
        return "YunhuUserAdapter"

    def _load_accounts(self) -> dict:
        from ErisPulse.runtime.config_schema import dict_to_dataclass
        from ErisPulse.Core.config import config as config_mgr

        key = f"{self._get_config_key()}.accounts"
        data = config_mgr.getConfig(key)

        if not data:
            old_config = config_mgr.getConfig(self._get_config_key())
            if old_config and "accounts" in old_config:
                data = old_config["accounts"]
            else:
                self._get_logger().info("未找到账户配置，创建默认配置模板")
                data = {
                    "default": {
                        "email": "your_email@example.com",
                        "password": "your_password",
                        "token": "",
                        "platform": "windows",
                        "device_id": "",
                        "enabled": True,
                    }
                }
                try:
                    config_mgr.setConfig(key, data)
                    self._get_logger().info("已写入默认配置模板，请修改 config.toml 中的账户信息")
                except Exception as e:
                    self._get_logger().error(f"保存默认配置失败: {e}")

        accounts = {}
        for name, account_data in data.items():
            if not isinstance(account_data, dict):
                continue

            email = account_data.get("email", "")
            password = account_data.get("password", "")
            token = account_data.get("token", "")

            template_emails = {"your_email@example.com"}
            template_passwords = {"your_password"}
            if not token and email in template_emails and password in template_passwords:
                self._get_logger().warning(f"跳过模板账户: {name}，请修改配置")
                continue

            if not token and (not email or not password):
                self._get_logger().warning(
                    f"跳过账户: {name}，token 与邮箱密码均未完整配置（二选一）"
                )
                continue

            instance = dict_to_dataclass(YunhuUserAccountConfig, account_data)
            instance.name = name
            accounts[name] = instance

        self._get_logger().info(f"加载 {len(accounts)} 个账户")
        return accounts

    @staticmethod
    def _normalize_ws_platform(value: str) -> str:
        """归一化 WS 登录平台取值（官方大小写敏感：windows/macos/linux/android/ios/fuchsia/Web）"""
        raw = str(value or "windows").strip()
        key = raw.lower()
        if key == "mac":
            return "macos"
        if key == "web":
            return "Web"
        if key in {"windows", "macos", "linux", "android", "ios", "fuchsia"}:
            return key
        return raw

    async def _login_account(
        self, account_name: str, account_config: YunhuUserAccountConfig
    ) -> Optional[str]:
        """登录账户：配置了 token 则直接使用（优先），否则邮箱登录换取 token

        登录/用户信息响应 debug 日志经脱敏：token/secret/password 字段值
        替换为 ``***``，不整包打印凭据。

        :param account_name: 账户名
        :param account_config: 账户配置实例
        :return: 登录成功的用户 ID；失败返回 None
        """
        http_client = None
        account_config.platform = self._normalize_ws_platform(account_config.platform)
        try:
            if account_config.token:
                self.logger.info(f"正在使用 token 登录账户: {account_name}")
                http_client = YunhuHTTPClient(token=account_config.token)
            else:
                self.logger.info(f"正在登录账户: {account_name} ({account_config.email})")

                http_client = YunhuHTTPClient()

                login_response = await http_client.email_login(
                    email=account_config.email,
                    password=account_config.password,
                    device_id=account_config.device_id or uuid.uuid4().hex,
                    platform=account_config.platform,
                )

                self.logger.debug(f"登录响应: {_redact_sensitive_fields(login_response)}")

                if not login_response or login_response.get("code") != 1:
                    error_msg = (
                        login_response.get("msg", "登录失败")
                        if login_response
                        else "登录失败"
                    )
                    ban_reason = ((login_response or {}).get("data") or {}).get("banReason", "")
                    if ban_reason:
                        error_msg = f"{error_msg}（封禁原因: {ban_reason}）"
                    self.logger.error(f"账户 {account_name} 登录失败: {error_msg}")
                    return None

                token = login_response.get("data", {}).get("token", "")
                if not token:
                    self.logger.error(f"账户 {account_name} 未获取到 token")
                    return None

                http_client.set_token(token)

            user_info_response = await http_client.get_user_info()

            self.logger.debug(f"用户信息响应: {_redact_sensitive_fields(user_info_response)}")

            data = user_info_response.get("data")
            user_id = data.id if data else ""

            if not user_id:
                hint = "，token 可能无效" if account_config.token else ""
                self.logger.error(f"账户 {account_name} 获取用户信息失败{hint}")
                return None

            self.logger.info(f"账户 {account_name} 登录成功，用户ID: {user_id}")

            self._user_ids[account_name] = str(user_id)
            self._http_clients[account_name] = http_client

            return str(user_id)

        except Exception as e:
            self.logger.error(f"账户 {account_name} 登录异常: {e}")
            import traceback
            self.logger.debug(traceback.format_exc())
            return None
        finally:
            if http_client and account_name not in self._http_clients:
                await http_client.close()

    async def _handle_ws_event(
        self, ws_event: Dict[str, Any], account_name: str, user_id: str
    ) -> None:
        try:
            ob12_event = self.converter.convert(ws_event)

            if ob12_event:
                self.logger.debug(f"ob12 事件: {ob12_event}")
                ob12_event["self"]["user_id"] = user_id
                self._current_account = account_name

                if self.adapter:
                    await self.adapter.emit(ob12_event)
                else:
                    self.logger.warning("未设置 adapter，无法提交事件")

        except Exception as e:
            self.logger.error(f"账户 {account_name} 处理 WebSocket 事件失败: {e}")
            import traceback
            self.logger.debug(traceback.format_exc())

    async def _ws_listener(self, account_name: str, account_config: YunhuUserAccountConfig) -> None:
        retry_count = 0
        max_retries = self.WS_MAX_RETRIES
        reconnect_interval = self.config.ws_reconnect_interval if self._config_instance else self.DEFAULT_WS_RECONNECT_INTERVAL
        ws_timeout = self.config.ws_timeout if self._config_instance else self.DEFAULT_WS_TIMEOUT

        user_id = self._user_ids.get(account_name, "")
        if not user_id:
            self.logger.error(f"账户 {account_name} 没有有效的 user_id")
            return

        while self._running and retry_count < max_retries:
            try:
                self.logger.info(
                    f"账户 {account_name} 正在连接 WebSocket... (尝试 {retry_count + 1}/{max_retries})"
                )

                ws_client = YunhuWSClient(
                    token=self._http_clients[account_name].token,
                    user_id=user_id,
                    platform=account_config.platform,
                    device_id=account_config.device_id or uuid.uuid4().hex,
                    timeout=ws_timeout,
                    decode=True,
                    mode="black",
                    blacklist=["heartbeat_ack"],
                )

                self._ws_clients[account_name] = ws_client

                await self.emit_meta("connect", user_id)

                async for ws_event in ws_client.connect():
                    if not self._running:
                        break

                    asyncio.create_task(
                        self._handle_ws_event(ws_event, account_name, user_id)
                    )

                if not self._running:
                    break

                retry_count += 1
                self.logger.warning(
                    f"账户 {account_name} WebSocket 连接断开 (重试 {retry_count}/{max_retries})"
                )

                if retry_count < max_retries:
                    await asyncio.sleep(reconnect_interval)
                else:
                    self.logger.error(f"账户 {account_name} 达到最大重试次数")
                    break

            except Exception as e:
                retry_count += 1
                self.logger.error(
                    f"账户 {account_name} WebSocket 连接异常 (重试 {retry_count}/{max_retries}): {e}"
                )

                if retry_count < max_retries:
                    await asyncio.sleep(reconnect_interval)
                else:
                    self.logger.error(f"账户 {account_name} 达到最大重试次数")
                    break

            finally:
                try:
                    await self.emit_meta("disconnect", user_id)
                except Exception as e:
                    # 重连间隙 disconnect meta 事件发送失败不阻塞重连
                    self.logger.debug(f"账户 {account_name} 发送 disconnect meta 失败(忽略): {e}")
                if account_name in self._ws_clients:
                    del self._ws_clients[account_name]

    async def _friend_request_poller(self, account_name: str, account_config: YunhuUserAccountConfig) -> None:
        """好友申请轮询协程：云湖用户端不推送申请事件，按 poll_interval 拉取并 diff 合成 request 事件"""
        interval = max(int(account_config.poll_interval), 5)
        while self._running:
            try:
                await asyncio.sleep(interval)
            except asyncio.CancelledError:
                # 关闭时轮询任务被取消，退出循环
                self.logger.debug(f"账户 {account_name} 好友申请轮询收到取消信号，退出")
                break
            if not self._running:
                break
            try:
                await self._poll_friend_requests_once(account_name)
            except Exception as e:
                self.logger.debug(f"账户 {account_name} 拉取好友申请失败: {e}")

    async def _poll_friend_requests_once(self, account_name: str) -> None:
        """拉取一次好友申请列表，对快照 diff 后为新增申请合成事件并分发"""
        http_client = self._http_clients.get(account_name)
        if not http_client:
            return

        response = await http_client.friend_request_list()
        entries = (response or {}).get("requests") or []
        if not isinstance(entries, list):
            return

        current: Dict[str, Dict[str, Any]] = {}
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            # 群申请走不到好友同意端点，这里只关注好友申请
            if entry.get("target_type", 1) == 2:
                continue
            user_id = str(entry.get("inviter_id", "") or "")
            if user_id:
                current[user_id] = entry

        seen = self._friend_request_seen.setdefault(account_name, {})
        # 已不在列表中的申请清理快照，同一用户再次申请时可重新触发事件
        for user_id in list(seen.keys() - current.keys()):
            del seen[user_id]

        fresh = {uid: entry for uid, entry in current.items() if uid not in seen}
        if not fresh:
            return
        seen.update(fresh)

        for user_id, entry in fresh.items():
            event = self._build_friend_request_event(account_name, user_id, entry)
            self._current_account = account_name
            await self.adapter.emit(event)

    def _build_friend_request_event(
        self, account_name: str, user_id: str, entry: Dict[str, Any]
    ) -> Dict[str, Any]:
        """合成标准好友申请 request 事件（request_id 为平台申请 ID，缺省回退申请方 user_id）"""
        return {
            "id": str(uuid.uuid4()),
            "time": int(time.time()),
            "type": "request",
            "detail_type": "friend",
            "platform": self._platform,
            "self": {
                "platform": self._platform,
                "user_id": self._user_ids.get(account_name, ""),
            },
            "user_id": user_id,
            "user_nickname": str(entry.get("name", "") or ""),
            "comment": str(entry.get("note", "") or ""),
            "request_id": str(entry.get("request_id") or user_id),
            "yunhu_user_raw": entry,
        }

    async def start(self) -> None:
        if self._running:
            self.logger.warning("适配器已在运行")
            return

        self._running = True

        from .Converter import YunhuUserConverter
        self.converter = YunhuUserConverter()

        enabled = self.enabled_accounts
        if not enabled:
            self.logger.warning("没有找到启用的账户配置")
            self._running = False
            return

        self.logger.info(f"找到 {len(enabled)} 个启用的账户")

        for account_name, account_config in enabled.items():
            user_id = await self._login_account(account_name, account_config)

            if user_id:
                coro = self._ws_listener(account_name, account_config)
                # 生命周期任务使用 spawn_background（owner 归属，shutdown 自动回收）
                task = (
                    spawn_background(coro) if spawn_background is not None else asyncio.create_task(coro)
                )
                self._ws_tasks[account_name] = task
                self.logger.info(f"账户 {account_name} WebSocket 监听任务已启动")

                if account_config.poll_friend_requests:
                    poll_coro = self._friend_request_poller(account_name, account_config)
                    self._poll_tasks[account_name] = (
                        spawn_background(poll_coro) if spawn_background is not None else asyncio.create_task(poll_coro)
                    )
                    self.logger.info(
                        f"账户 {account_name} 好友申请轮询已启动（间隔 {account_config.poll_interval} 秒）"
                    )

        self.logger.info("YunhuUserAdapter 已启动")

    async def shutdown(self) -> None:
        self.logger.info("正在关闭 YunhuUserAdapter...")

        self._running = False

        for account_name, ws_client in list(self._ws_clients.items()):
            try:
                if ws_client:
                    await ws_client.close()
                self.logger.info(f"账户 {account_name} WebSocket 已关闭")
            except Exception as e:
                self.logger.error(f"关闭账户 {account_name} WebSocket 时出错: {e}")

        for account_name, http_client in list(self._http_clients.items()):
            try:
                if http_client:
                    await http_client.close()
            except Exception as e:
                self.logger.error(f"关闭账户 {account_name} HTTP 客户端时出错: {e}")

        for account_name, task in list(self._ws_tasks.items()):
            if task and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    # WS 监听任务按预期取消
                    self.logger.debug(f"账户 {account_name} WS 任务取消确认")
                self.logger.info(f"账户 {account_name} 任务已取消")

        for account_name, task in list(self._poll_tasks.items()):
            if task and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    # 好友申请轮询任务按预期取消
                    self.logger.debug(f"账户 {account_name} 轮询任务取消确认")

        self._ws_clients.clear()
        self._http_clients.clear()
        self._ws_tasks.clear()
        self._poll_tasks.clear()
        self._friend_request_seen.clear()
        self._user_ids.clear()

        for account_name, account in self.enabled_accounts.items():
            user_id = self._user_ids.get(account_name, "")
            if user_id:
                try:
                    await self.emit_meta("disconnect", user_id)
                except Exception as e:
                    # 关闭期 disconnect meta 事件发送失败不阻塞清理
                    self.logger.debug(f"账户 {account_name} 关闭时发送 disconnect meta 失败(忽略): {e}")

        self.logger.info("YunhuUserAdapter 已关闭")

    def _get_account_by_user_id(self, user_id: str) -> Optional[str]:
        for name, uid in self._user_ids.items():
            if uid == user_id:
                return name
        return None

    def _get_http_client(self, account_name: str) -> Optional[YunhuHTTPClient]:
        return self._http_clients.get(account_name)

    def get_current_account_name(self) -> Optional[str]:
        """当前事件所属账户名（Send 未显式 Using 时兜底）"""
        return getattr(self, "_current_account", None)

    def _resolve_to_account_name(self, account_id: Optional[str] = None) -> Optional[str]:
        # 先按 user_id（账户绑定的云湖用户）映射，再走框架统一解析
        # （未知 id 由 _resolve_account 记 WARNING 并回退第一个启用账户，不静默错位）
        if account_id is not None:
            if account_id in self._user_ids:
                return account_id
            mapped = self._get_account_by_user_id(account_id)
            if mapped:
                return mapped
        if getattr(self, "_accounts_data", None) is None:
            # 未注册多账户表：回退第一个账户
            for name in self._user_ids:
                return name
            return None
        try:
            name, _cfg = self._resolve_account(account_id)
        except ValueError as e:
            # 无可用启用账户时返回 None（软降级）
            self.logger.debug(f"账户解析失败(返回 None): {account_id!r}: {e}")
            return None
        return name or None

    async def _handle_friend_request(
        self, request_id: str, approve: bool, *, account_id: Optional[str] = None, **kwargs
    ) -> dict:
        """同意/忽略好友申请

        :param request_id: 平台申请 ID（申请事件的 request_id），也兼容申请方 user_id
        :param approve: True 同意，False 忽略
        """
        if not request_id:
            return self.make_error(retcode=10003, message="缺少 request_id")

        account_name = self._resolve_to_account_name(account_id)
        if not account_name:
            return self.make_error(retcode=10003, message="没有可用的账户")

        http_client = self._http_clients.get(account_name)
        if not http_client:
            return self.make_error(retcode=10003, message=f"账户 {account_name} 的 HTTP 客户端未初始化")

        try:
            if approve:
                response = await http_client.friend_agree_apply(
                    str(request_id),
                    description=str(kwargs.get("comment", "") or ""),
                )
            else:
                response = await http_client.friend_ignore_apply(str(request_id))
            result = ResponseFormatter.from_platform_response(response)
            if result["status"] == "ok":
                return self.make_response(raw=response)
            return result
        except Exception as e:
            self.logger.error(f"账户 {account_name} 处理好友申请失败: {e}")
            return ResponseFormatter.error(e)

    async def call_api(self, endpoint: str, _account_id: str = None, **params) -> Dict[str, Any]:
        try:
            # 本地元动作：不依赖账户与网络
            if endpoint == "get_supported_actions":
                return await self.Api.get_supported_actions()
            if endpoint == "get_version":
                return await self.Api.get_version()
            if endpoint == "get_status":
                return await self.Api.get_status()

            # 标准字段 account_id 与旧名 _account_id 双兼容（ApiDSL.Using 传标准名）
            account_id = params.pop("account_id", None) or _account_id
            account_name = self._resolve_to_account_name(account_id)
            if not account_name:
                return self.make_error(retcode=10003, message="没有可用的账户")

            http_client = self._http_clients.get(account_name)
            if not http_client:
                return self.make_error(retcode=10003, message="HTTP 客户端未初始化")

            standard_actions = {
                "get_self_info", "get_user_info", "get_friend_list",
                "get_group_info", "get_group_list", "get_group_member_info",
                "get_group_member_list", "set_group_name", "delete_message",
                "upload_file", "get_file",
            }
            if endpoint in standard_actions:
                api = self.Api.Using(account_name)
                method = getattr(api, endpoint)
                accepted = set(inspect.signature(method).parameters)
                kwargs = {k: v for k, v in params.items() if k in accepted}
                return await method(**kwargs)

            if endpoint == "/send":
                return await self._api_send_message(http_client, params)
            elif endpoint == "/edit":
                return await self._api_edit_message(http_client, params)
            elif endpoint == "/recall":
                return await self._api_recall_message(http_client, params)
            elif endpoint == "/recall_batch":
                return await self._api_recall_batch(http_client, params)
            elif endpoint == "/list":
                return await self._api_list_messages(http_client, params)
            elif endpoint == "/list_by_seq":
                return await self._api_list_by_seq(http_client, params)
            elif endpoint == "/list_by_mid_seq":
                return await self._api_list_by_mid_seq(http_client, params)
            elif endpoint == "/list_edit_record":
                return await self._api_list_edit_record(http_client, params)
            elif endpoint == "/button_report":
                return await self._api_button_report(http_client, params)
            else:
                return self.make_error(retcode=10002, message=f"不支持的端点: {endpoint}")

        except Exception as e:
            self.logger.error(f"call_api 调用失败: {e}")
            return self.make_error(retcode=33001, message=str(e))

    async def _api_send_message(
        self, http_client: YunhuHTTPClient, params: Dict[str, Any]
    ) -> Dict[str, Any]:
        import uuid

        target_type = params.get("target_type", "group")
        target_id = params.get("target_id")
        message = params.get("message")

        chat_type = CHAT_TYPE_MAP.get(target_type, 2)

        content = {"text": message.get("text", "")}
        if "buttons" in message:
            import json
            content["buttons"] = json.dumps(message["buttons"])
        if "mentioned_id" in message:
            content["mentioned_id"] = message["mentioned_id"]
        if "quote_msg_id" in message:
            content["quote_msg_text"] = ""

        response = await http_client.send_message(
            chat_id=target_id,
            chat_type=chat_type,
            msg_id=uuid.uuid4().hex,
            msg_type=message.get("msg_type", 1),
            content=content,
            quote_msg_id=message.get("quote_msg_id"),
            media=message.get("media"),
        )

        return ResponseFormatter.from_platform_response(response)

    async def _api_edit_message(
        self, http_client: YunhuHTTPClient, params: Dict[str, Any]
    ) -> Dict[str, Any]:
        from .utils.constants import CONTENT_TYPE_MAP

        target_type = params.get("target_type", "group")
        target_id = params.get("target_id")
        msg_id = params.get("msg_id")
        text = params.get("text", "")
        content_type = params.get("content_type", "text")

        ct = CONTENT_TYPE_MAP.get(content_type, 1)
        chat_type = CHAT_TYPE_MAP.get(target_type, 2)

        response = await http_client.edit_message(
            chat_id=target_id,
            chat_type=chat_type,
            msg_id=msg_id,
            text=text,
            msg_type=ct,
        )

        return ResponseFormatter.from_platform_response(response)

    async def _api_recall_message(
        self, http_client: YunhuHTTPClient, params: Dict[str, Any]
    ) -> Dict[str, Any]:
        target_type = params.get("target_type", "group")
        target_id = params.get("target_id")
        msg_id = params.get("msg_id")

        chat_type = CHAT_TYPE_MAP.get(target_type, 2)

        response = await http_client.recall_message(
            chat_id=target_id, chat_type=chat_type, msg_id=msg_id
        )

        return ResponseFormatter.from_platform_response(response)

    async def _api_recall_batch(
        self, http_client: YunhuHTTPClient, params: Dict[str, Any]
    ) -> Dict[str, Any]:
        target_type = params.get("target_type", "group")
        target_id = params.get("target_id")
        msg_id_list = params.get("msg_id_list", [])

        chat_type = CHAT_TYPE_MAP.get(target_type, 2)

        response = await http_client.recall_msg_batch(
            chat_id=target_id, chat_type=chat_type, msg_id_list=msg_id_list
        )

        return ResponseFormatter.from_platform_response(response)

    async def _api_list_messages(
        self, http_client: YunhuHTTPClient, params: Dict[str, Any]
    ) -> Dict[str, Any]:
        chat_id = params.get("chat_id")
        chat_type = params.get("chat_type", 2)
        msg_count = params.get("msg_count", 1)
        msg_id = params.get("msg_id", "")

        response = await http_client.list_msg(
            chat_id=chat_id, chat_type=chat_type, msg_count=msg_count, msg_id=msg_id
        )

        return ResponseFormatter.from_platform_response(response)

    async def _api_list_by_seq(
        self, http_client: YunhuHTTPClient, params: Dict[str, Any]
    ) -> Dict[str, Any]:
        chat_id = params.get("chat_id")
        chat_type = params.get("chat_type", 2)
        msg_start = params.get("msg_start", 0)

        response = await http_client.list_msg_by_seq(
            chat_id=chat_id, chat_type=chat_type, msg_start=msg_start
        )

        return ResponseFormatter.from_platform_response(response)

    async def _api_list_by_mid_seq(
        self, http_client: YunhuHTTPClient, params: Dict[str, Any]
    ) -> Dict[str, Any]:
        chat_id = params.get("chat_id")
        chat_type = params.get("chat_type", 2)
        msg_id = params.get("msg_id", "")
        msg_count = params.get("msg_count", 1)
        msg_seq = params.get("msg_seq", -1)

        response = await http_client.list_msg_by_mid_seq(
            chat_id=chat_id,
            chat_type=chat_type,
            msg_id=msg_id,
            msg_count=msg_count,
            msg_seq=msg_seq,
        )

        return ResponseFormatter.from_platform_response(response)

    async def _api_list_edit_record(
        self, http_client: YunhuHTTPClient, params: Dict[str, Any]
    ) -> Dict[str, Any]:
        msg_id = params.get("msg_id")
        size = params.get("size", 10)
        page = params.get("page", 1)

        response = await http_client.list_msg_edit_record(
            msg_id=msg_id, size=size, page=page
        )

        return ResponseFormatter.from_platform_response(response)

    async def _api_button_report(
        self, http_client: YunhuHTTPClient, params: Dict[str, Any]
    ) -> Dict[str, Any]:
        chat_id = params.get("chat_id")
        chat_type = params.get("chat_type", 2)
        msg_id = params.get("msg_id")
        user_id = params.get("user_id")
        button_value = params.get("button_value")

        response = await http_client.button_report(
            chat_id=chat_id,
            chat_type=chat_type,
            msg_id=msg_id,
            user_id=user_id,
            button_value=button_value,
        )

        return ResponseFormatter.from_platform_response(response)
