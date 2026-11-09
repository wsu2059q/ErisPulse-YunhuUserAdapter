"""基线协议偏差修复回归：chat_type 映射、事件 id 唯一性、message_id 必在、事件时间"""

from YunhuUserAdapter.Converter import YunhuUserConverter


def _ws_message(chat_type: int, msg_id: str = "m1", timestamp_ms: int = 1700000000000) -> dict:
    return {
        "info": {"cmd": "push_message"},
        "data": {
            "msg": {
                "chat_type": chat_type,
                "chat_id": "c1",
                "msg_id": msg_id,
                "content_type": 1,
                "content": {"text": "hello"},
                "sender": {"chat_id": "u1", "name": "用户"},
                "timestamp": timestamp_ms,
            }
        },
    }


def test_chat_type_bot_maps_to_private():
    conv = YunhuUserConverter()
    event = conv.convert(_ws_message(chat_type=3))
    assert event["detail_type"] == "private"
    # 原始 chat_type 保留在 raw 中
    assert event["yunhu_user_raw"]["data"]["msg"]["chat_type"] == 3


def test_message_id_always_present():
    conv = YunhuUserConverter()
    event = conv.convert(_ws_message(chat_type=1, msg_id="m42"))
    assert event["message_id"] == "m42"

    event2 = conv.convert(_ws_message(chat_type=1, msg_id=""))
    assert event2["message_id"] == ""


def test_event_time_uses_message_timestamp():
    conv = YunhuUserConverter()
    event = conv.convert(_ws_message(chat_type=1, timestamp_ms=1700000000000))
    assert event["time"] == 1700000000


def test_edit_event_id_differs_from_create():
    conv = YunhuUserConverter()
    created = conv.convert(_ws_message(chat_type=1, msg_id="m1"))
    edited = conv.convert(
        {
            "info": {"cmd": "edit_message"},
            "data": {
                "msg": {
                    "chat_type": 1,
                    "chat_id": "c1",
                    "msg_id": "m1",
                    "sender": {"chat_id": "u1", "name": "用户"},
                    "edit_time": 1700000001000,
                }
            },
        }
    )
    assert edited["type"] == "notice"
    assert edited["detail_type"] == "message_edit"
    assert edited["id"] == "edit:m1"
    assert created["id"] != edited["id"]
