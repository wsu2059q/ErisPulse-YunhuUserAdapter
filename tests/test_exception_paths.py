"""异常路径：WS 断线/坏帧/接收超时、API 异常、媒体解码失败与关闭清理的留痕与软降级（离线桩）。"""

import asyncio
import logging
from types import SimpleNamespace

import pytest
from ErisPulse.Core.Bases.websocket import WSMessage

from YunhuUserAdapter.client import ws as ws_mod
from YunhuUserAdapter.client.ws import YunhuWSClient
from YunhuUserAdapter.Core import YunhuUserAdapter
from YunhuUserAdapter.utils.media_handler import MediaHandler


class _OfflineAdapter(YunhuUserAdapter):
    """离线桩：accounts 不经配置存储，直接返回注入的账户字典。"""

    @property
    def accounts(self):
        return self._offline_accounts


def test_bad_protobuf_frame_skipped_with_debug(caplog):
    """坏响应：非法 protobuf 帧返回 None 并 debug 留痕，不打印帧内容与 token。"""
    c = YunhuWSClient(token="tok-secret", user_id="u1")
    with caplog.at_level(logging.DEBUG):
        assert c._parse_message(b"\xff\xff\xff\xff") is None
    assert any("Protobuf 解析错误" in r.message for r in caplog.records)
    assert all("tok-secret" not in r.getMessage() for r in caplog.records)


@pytest.mark.asyncio
async def test_ws_connect_failure_warns_without_token(monkeypatch, caplog):
    """断线：WS 连接失败 warning 留痕（带 user_id），迭代正常结束且不泄漏 token。"""
    c = YunhuWSClient(token="tok-secret", user_id="u1")

    async def broken_connect(url, **kwargs):
        raise ConnectionError("stub ws reset")

    monkeypatch.setattr(ws_mod.client, "ws_connect", broken_connect)
    with caplog.at_level(logging.DEBUG):
        events = [ev async for ev in c.connect()]
    assert events == []
    assert any(
        r.levelno == logging.WARNING and "u1" in r.message and "连接错误" in r.message
        for r in caplog.records
    )
    assert all("tok-secret" not in r.getMessage() for r in caplog.records)
    assert c._running is False


@pytest.mark.asyncio
async def test_ws_receive_timeout_continues_then_close(monkeypatch, caplog):
    """超时：接收超时后继续等待下一帧，CLOSE 帧 info 留痕并结束迭代。"""
    c = YunhuWSClient(token="tok-secret", user_id="u1")

    class _StubWS:
        closed = False

        def __init__(self):
            self.calls = 0

        async def send_text(self, text):
            pass

        async def receive(self):
            self.calls += 1
            if self.calls == 1:
                raise asyncio.TimeoutError()
            return SimpleNamespace(type=WSMessage.CLOSE)

        async def close(self):
            self.closed = True

    stub = _StubWS()

    async def fake_connect(url, **kwargs):
        return stub

    monkeypatch.setattr(ws_mod.client, "ws_connect", fake_connect)
    with caplog.at_level(logging.DEBUG):
        events = [ev async for ev in c.connect()]
    assert events == []
    assert stub.calls >= 2
    assert any("连接关闭" in r.message for r in caplog.records)
    assert stub.closed is True


@pytest.mark.asyncio
async def test_api_exception_returns_failed_response(caplog):
    """断线：平台调用超时返回失败响应（33001）并 warning 留痕（带账户名）。"""
    api = YunhuUserAdapter.Api.__new__(YunhuUserAdapter.Api)
    api._adapter = SimpleNamespace(logger=logging.getLogger("yunhu_user.test.api"))
    api._account_id = "main"

    async def timeout_coro():
        raise asyncio.TimeoutError("stub api timeout")

    with caplog.at_level(logging.DEBUG):
        resp = await api._wrap_platform(timeout_coro())
    assert resp["status"] == "failed"
    assert resp["retcode"] == 33001
    assert any(
        r.levelno == logging.WARNING and "main" in r.message and "API 调用异常" in r.message
        for r in caplog.records
    )


@pytest.mark.asyncio
async def test_ws_listener_finally_disconnect_failure_logs_debug(monkeypatch, caplog):
    """清理路径：监听重试间隙 disconnect 事件失败 debug 留痕，不抛出。"""
    from YunhuUserAdapter import Core as yh_core

    ad = _OfflineAdapter.__new__(_OfflineAdapter)
    ad.logger = logging.getLogger("yunhu_user.test.listener")
    ad._running = True
    ad._offline_accounts = {}
    ad._config_instance = None
    ad._http_clients = {"main": SimpleNamespace(token="tok-secret")}
    ad._ws_clients = {}
    ad._user_ids = {"main": "u1"}

    async def broken_meta(*args, **kwargs):
        raise RuntimeError("stub meta broken")

    async def fake_sleep(seconds):
        ad._running = False

    ad.emit_meta = broken_meta
    monkeypatch.setattr(yh_core.asyncio, "sleep", fake_sleep)
    with caplog.at_level(logging.DEBUG):
        await asyncio.wait_for(
            ad._ws_listener("main", SimpleNamespace(platform="windows", device_id=None)),
            timeout=2,
        )
    assert any("disconnect meta 失败" in r.message for r in caplog.records)
    assert any(
        r.levelno == logging.ERROR and "WebSocket 连接异常" in r.message
        for r in caplog.records
    )
    assert "main" not in ad._ws_clients


@pytest.mark.asyncio
async def test_shutdown_ws_close_failure_logs_error(caplog):
    """清理路径：关闭期 WS close 失败 error 留痕，shutdown 不抛出。"""
    ad = _OfflineAdapter.__new__(_OfflineAdapter)
    ad.logger = logging.getLogger("yunhu_user.test.shutdown")
    ad._running = True
    ad._offline_accounts = {}

    class _BrokenWSClient:
        async def close(self):
            raise OSError("stub close broken")

    ad._ws_clients = {"main": _BrokenWSClient()}
    ad._http_clients = {}
    ad._ws_tasks = {}
    ad._poll_tasks = {}
    ad._friend_request_seen = {}
    ad._user_ids = {}
    with caplog.at_level(logging.DEBUG):
        await asyncio.wait_for(ad.shutdown(), timeout=2)
    assert any(
        r.levelno == logging.ERROR and "关闭账户 main WebSocket 时出错" in r.message
        for r in caplog.records
    )
    assert ad._running is False


def test_media_bad_data_uri_returns_none(caplog):
    """坏响应：非法 data: URI 解码返回 None 并 debug 留痕，不打印媒体内容。"""
    with caplog.at_level(logging.DEBUG):
        assert MediaHandler._decode_inline_media("data:text/plain;base64,@@@invalid") is None
    assert any("data: URI 解码失败" in r.message for r in caplog.records)