"""用户端契约修正与协议扩展（离线）。"""

import pytest


@pytest.mark.asyncio
async def test_friend_and_group_payload_contracts():
    from YunhuUserAdapter.client.http import YunhuHTTPClient

    http = YunhuHTTPClient(token="t")
    calls = []

    async def fake_json(path, payload):
        calls.append((path, payload))
        return {"code": 1, "msg": "success"}

    http._json_request = fake_json

    await http.friend_apply("u1", "hi")
    assert calls[-1] == ("/friend/apply", {"chatId": "u1", "chatType": 1, "remark": "hi"})

    await http.friend_handle_apply(12, agree=1)
    assert calls[-1] == ("/friend/agree-apply", {"id": 12, "agree": 1})

    await http.friend_ignore_apply_by_id(12)
    assert calls[-1] == ("/friend/ignore-apply", {"id": 12, "ignore": 1})

    await http.friend_delete("u1")
    assert calls[-1] == ("/friend/delete-friend", {"chatId": "u1", "chatType": 1})

    await http.group_invite("g1", ["u1", "u2"])
    assert calls[-2] == (
        "/group/invite", {"chatId": "u1", "chatType": 1, "groupId": "g1"}
    )
    assert calls[-1] == (
        "/group/invite", {"chatId": "u2", "chatType": 1, "groupId": "g1"}
    )

    await http.group_gag_member("g1", "u1", 600)
    assert calls[-1] == (
        "/group/gag-member", {"groupId": "g1", "userId": "u1", "gag": 600}
    )


@pytest.mark.asyncio
async def test_resolve_apply_id_accepts_request_or_user_id():
    from YunhuUserAdapter.client.http import YunhuHTTPClient

    http = YunhuHTTPClient(token="t")

    async def fake_list():
        return {"requests": [{"request_id": 42, "inviter_id": "u1"}]}

    http.friend_request_list = fake_list
    assert await http.resolve_apply_id("u1") == 42
    assert await http.resolve_apply_id(42) == 42
    assert await http.resolve_apply_id("nope") is None


def _msg_event(content_type, content, chat_type=2, cmd="push_message"):
    return {
        "info": {"cmd": cmd, "seq": "1"},
        "data": {
            "any": "",
            "msg": {
                "msg_id": "m1",
                "msg_seq": 5,
                "chat_id": "g1",
                "chat_type": chat_type,
                "content_type": content_type,
                "content": content,
                "sender": {"chat_id": "u2", "name": "发送者"},
                "timestamp": 1700000000000,
            },
        },
    }


def test_inbound_mentions_are_parsed():
    from YunhuUserAdapter.Converter import YunhuUserConverter

    event = YunhuUserConverter().convert(
        _msg_event(1, {"text": "你好", "mentioned_id": ["u9"]})
    )
    mentions = [seg for seg in event["message"] if seg["type"] == "mention"]
    assert mentions and mentions[0]["data"]["user_id"] == "u9"


def test_post_and_live_content_types():
    from YunhuUserAdapter.Converter import YunhuUserConverter

    post = YunhuUserConverter().convert(
        _msg_event(6, {"post_id": "p1", "post_title": "标题"})
    )
    assert any(seg["type"] == "yunhu_user_post" for seg in post["message"])

    live = YunhuUserConverter().convert(
        _msg_event(12, {"call_text": "live", "live_status": 1})
    )
    assert any(seg["type"] == "yunhu_user_live" for seg in live["message"])


def test_file_send_uses_official_schema():
    from YunhuUserAdapter.Converter import YunhuUserConverter

    event = YunhuUserConverter().convert(
        {
            "info": {"cmd": "file_send_message"},
            "data": {
                "user_id": "u1",
                "chat_id": "g1",
                "chat_type": 2,
                "typ": "file",
                "data": "{}",
                "send_did": "d1",
                "session_id": "s1",
            },
        }
    )
    assert event["detail_type"] == "yunhu_user_file_send"
    assert event["user_id"] == "u1"
    assert event["group_id"] == "g1"
    assert event["yunhu_user_file_send"]["send_did"] == "d1"


def test_board_dismiss_and_new_cmds():
    from YunhuUserAdapter.Converter import YunhuUserConverter

    conv = YunhuUserConverter()
    dismiss = conv.convert(
        {
            "info": {"cmd": "bot_board_message_dismiss"},
            "data": {"board": {"bot_id": "b1", "chat_id": "g1", "chat_type": 2}},
        }
    )
    assert dismiss["yunhu_user_bot_board"]["action"] == "dismiss"

    risk = conv.convert(
        {"info": {"cmd": "risk_warning"}, "data": {"chat_id": "g1", "chat_type": 2, "content": "x"}}
    )
    assert risk["detail_type"] == "yunhu_user_risk_warning"

    live = conv.convert(
        {"info": {"cmd": "live_video_user_hang_up"}, "data": {"chat_id": "g1", "chat_type": 2, "typ": "live_video_user_hang_up"}}
    )
    assert live["detail_type"] == "yunhu_user_live"

    signal = conv.convert(
        {"info": {"cmd": "keepalive"}, "data": {"user_id": "u1", "other_id": "u2"}}
    )
    assert signal["detail_type"] == "yunhu_user_signal"

    blocked = conv.convert(
        {
            "info": {"cmd": "blocked_message"},
            "data": {"msg": {"msg_id": "m1", "chat_id": "g1", "chat_type": 2}},
        }
    )
    assert blocked["detail_type"] == "yunhu_user_blocked_message"


def test_ws_platform_normalization():
    from YunhuUserAdapter.Core import YunhuUserAdapter

    assert YunhuUserAdapter._normalize_ws_platform("mac") == "macos"
    assert YunhuUserAdapter._normalize_ws_platform("web") == "Web"
    assert YunhuUserAdapter._normalize_ws_platform("Web") == "Web"
    assert YunhuUserAdapter._normalize_ws_platform("linux") == "linux"


def test_friend_request_event_uses_platform_request_id():
    from YunhuUserAdapter.Core import YunhuUserAdapter

    ad = YunhuUserAdapter.__new__(YunhuUserAdapter)
    ad._user_ids = {"default": "self-1"}
    event = ad._build_friend_request_event(
        "default", "u1", {"request_id": 42, "inviter_id": "u1", "name": "申请人"}
    )
    assert event["request_id"] == "42"
    assert event["user_id"] == "u1"


def test_response_formatter_accepts_json_response():
    from YunhuUserAdapter.utils.response_formatter import ResponseFormatter

    ok = ResponseFormatter.from_platform_response({"code": 1, "msg": "success"})
    assert ok["status"] == "ok"
    bad = ResponseFormatter.from_platform_response({"code": -1, "msg": "失败"})
    assert bad["status"] == "failed"
    assert bad["retcode"] == 34100
    assert bad["message"] == "失败"


class _GroupHTTP:
    def __init__(self):
        self.edit_args = None

    async def group_info(self, group_id):
        return {
            "status": {"code": 1, "msg": ""},
            "data": {
                "group_id": group_id,
                "name": "旧名",
                "avatar_url": "https://a",
                "introduction": "简介",
                "headcount": "5",
                "owner": "o1",
                "limited_msg_type": "1,2",
                "direct_join": False,
                "history_msg": True,
                "category_name": "分类",
                "category_id": "9",
                "private": False,
                "hide_group_members": True,
            },
        }

    async def group_edit(self, group_id, **fields):
        self.edit_args = (group_id, fields)
        return {"status": {"code": 1, "msg": ""}}
    async def group_member_list(self, group_id, keywords=""):
        return {
            "status": {"code": 1, "msg": ""},
            "user": [
                {
                    "user_info": {
                        "user_id": "u1",
                        "name": "昵称",
                        "avatar_url": "https://u",
                        "is_vip": 1,
                    },
                    "is_gag": False,
                    "gag_timestamp": 0,
                }
            ],
        }


def _make_api_adapter(http):
    from types import SimpleNamespace

    from YunhuUserAdapter.Core import YunhuUserAdapter

    ad = YunhuUserAdapter.__new__(YunhuUserAdapter)
    ad._accounts_data = {"default": SimpleNamespace(enabled=True)}
    ad._http_clients = {"default": http}
    ad._user_ids = {"default": "self-1"}
    import logging

    ad.logger = logging.getLogger("yh-test")
    return ad, YunhuUserAdapter.Api(ad)


@pytest.mark.asyncio
async def test_group_info_and_member_normalization():
    http = _GroupHTTP()
    ad, api = _make_api_adapter(http)

    info = await api.get_group_info("g1")
    assert info["data"]["group_id"] == "g1"
    assert info["data"]["group_name"] == "旧名"
    assert info["data"]["msg_type_limit"] == "1,2"
    assert info["data"]["group_owner"] == "o1"

    members = await api.get_group_member_list("g1")
    assert members["data"][0]["user_id"] == "u1"
    assert members["data"][0]["is_vip"] is True


@pytest.mark.asyncio
async def test_set_group_name_merges_existing_fields():
    http = _GroupHTTP()
    ad, api = _make_api_adapter(http)
    resp = await api.set_group_name("g1", "新名")
    assert resp["status"] == "ok"
    group_id, fields = http.edit_args
    assert group_id == "g1"
    assert fields["name"] == "新名"
    assert fields["history_msg"] is True
    assert fields["hide_group_members"] is True
    assert fields["category_id"] == 9

