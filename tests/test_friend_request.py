import asyncio
import logging

import YunhuUserAdapter.Core as core_mod
from YunhuUserAdapter.Core import YunhuUserAdapter, YunhuUserAccountConfig


def _entry(user_id: str, name: str = "申请人", note: str = "加个好友", **extra) -> dict:
    entry = {"inviter_id": user_id, "name": name, "note": note}
    entry.update(extra)
    return entry


class _Emitter:
    def __init__(self, emitted: list):
        self.emitted = emitted

    async def emit(self, event):
        self.emitted.append(event)


class _FakeHTTP:
    def __init__(self, entries=None, error=None):
        self.entries = entries or []
        self.error = error
        self.calls = 0

    async def friend_request_list(self):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return {"status": {"code": 1}, "requests": self.entries}


def _make_poll_adapter(http_client, emitted: list) -> YunhuUserAdapter:
    ad = YunhuUserAdapter.__new__(YunhuUserAdapter)
    ad._http_clients = {"default": http_client}
    ad._user_ids = {"default": "bot_1"}
    ad._friend_request_seen = {}
    ad.logger = logging.getLogger("yh-test")
    ad.adapter = _Emitter(emitted)
    return ad


def test_poll_synthesizes_request_event():
    http = _FakeHTTP([_entry("u1"), _entry("u2", name="张三", note="交个朋友")])
    emitted = []
    ad = _make_poll_adapter(http, emitted)

    asyncio.run(ad._poll_friend_requests_once("default"))

    assert len(emitted) == 2
    event = emitted[0]
    assert event["type"] == "request"
    assert event["detail_type"] == "friend"
    assert event["platform"] == "yunhu_user"
    assert event["self"] == {"platform": "yunhu_user", "user_id": "bot_1"}
    assert event["user_id"] == "u1"
    assert event["request_id"] == "u1"
    assert event["user_nickname"] == "申请人"
    assert event["comment"] == "加个好友"
    assert event["yunhu_user_raw"]["inviter_id"] == "u1"
    assert event["id"]
    assert isinstance(event["time"], int)
    assert emitted[1]["user_id"] == "u2"
    assert emitted[1]["user_nickname"] == "张三"


def test_poll_does_not_repeat_push():
    http = _FakeHTTP([_entry("u1")])
    emitted = []
    ad = _make_poll_adapter(http, emitted)

    asyncio.run(ad._poll_friend_requests_once("default"))
    asyncio.run(ad._poll_friend_requests_once("default"))
    asyncio.run(ad._poll_friend_requests_once("default"))

    assert http.calls == 3
    assert len(emitted) == 1


def test_poll_group_request_skipped():
    http = _FakeHTTP([_entry("g1", target_type=2, group_name="某群"), _entry("u3", target_type=1)])
    emitted = []
    ad = _make_poll_adapter(http, emitted)

    asyncio.run(ad._poll_friend_requests_once("default"))

    assert len(emitted) == 1
    assert emitted[0]["user_id"] == "u3"


def test_poll_resets_snapshot_for_reapply():
    http = _FakeHTTP([_entry("u1")])
    emitted = []
    ad = _make_poll_adapter(http, emitted)

    asyncio.run(ad._poll_friend_requests_once("default"))
    http.entries = []  # 申请被处理，从列表消失
    asyncio.run(ad._poll_friend_requests_once("default"))
    http.entries = [_entry("u1")]  # 同一用户再次申请
    asyncio.run(ad._poll_friend_requests_once("default"))

    assert len(emitted) == 2


def test_poller_loop_survives_failure(monkeypatch):
    http = _FakeHTTP(error=RuntimeError("network down"))
    emitted = []
    ad = _make_poll_adapter(http, emitted)
    ad._running = True

    sleeps = []

    async def fake_sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) >= 3:
            ad._running = False

    monkeypatch.setattr(core_mod.asyncio, "sleep", fake_sleep)
    config = YunhuUserAccountConfig(poll_interval=60)

    asyncio.run(ad._friend_request_poller("default", config))

    assert sleeps == [60, 60, 60]
    # 三轮 sleep 中前两轮拉取失败均被捕获，循环未中断
    assert http.calls == 2
    assert emitted == []


class _StubHTTP:
    def __init__(self, response):
        self.response = response
        self.agree_calls = []
        self.ignore_calls = []

    async def friend_agree_apply(self, user_id, description=""):
        self.agree_calls.append((user_id, description))
        return self.response

    async def friend_ignore_apply(self, user_id):
        self.ignore_calls.append(user_id)
        return self.response


def _make_request_adapter(http_client) -> YunhuUserAdapter:
    ad = YunhuUserAdapter.__new__(YunhuUserAdapter)
    ad._http_clients = {"default": http_client}
    ad._user_ids = {"default": "bot_1"}
    ad.logger = logging.getLogger("yh-test")
    return ad


def test_request_accept_returns_ok_format():
    http = _StubHTTP({"status": {"code": 1, "msg": ""}})
    ad = _make_request_adapter(http)

    async def _do():
        return await YunhuUserAdapter.Request(ad, "u9").accept(comment="欢迎")

    result = asyncio.run(_do())
    assert result["status"] == "ok"
    assert result["retcode"] == 0
    assert result["data"] is None
    assert result["message_id"] == ""
    assert result["message"] == ""
    assert http.agree_calls == [("u9", "欢迎")]


def test_request_reject_returns_failed_format():
    http = _StubHTTP({"status": {"code": 0, "msg": "申请已处理"}})
    ad = _make_request_adapter(http)

    async def _do():
        return await YunhuUserAdapter.Request(ad, "u9").reject()

    result = asyncio.run(_do())
    assert result["status"] == "failed"
    assert result["retcode"] == 34100
    assert result["data"] is None
    assert result["message"] == "申请已处理"
    assert http.ignore_calls == ["u9"]


def test_request_missing_id_returns_error():
    http = _StubHTTP({"status": {"code": 1}})
    ad = _make_request_adapter(http)

    async def _do():
        return await YunhuUserAdapter.Request(ad, "").accept()

    result = asyncio.run(_do())
    assert result["status"] == "failed"
    assert result["retcode"] == 10003
    assert http.agree_calls == []


def test_request_exception_returns_error():
    class _BrokenHTTP(_StubHTTP):
        async def friend_agree_apply(self, user_id, description=""):
            raise RuntimeError("boom")

    ad = _make_request_adapter(_BrokenHTTP({"status": {"code": 1}}))

    async def _do():
        return await YunhuUserAdapter.Request(ad, "u9").accept()

    result = asyncio.run(_do())
    assert result["status"] == "failed"
    assert "boom" in result["message"]
