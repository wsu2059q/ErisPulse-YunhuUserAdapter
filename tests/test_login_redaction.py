"""登录响应日志脱敏回归测试（离线桩）：token/secret 不得整包落日志。"""

import asyncio
from types import SimpleNamespace

from YunhuUserAdapter import Core as yh_core
from YunhuUserAdapter.Core import YunhuUserAccountConfig, YunhuUserAdapter

FAKE_TOKEN = "fake-user-token-for-offline-tests"


class _CapturingLogger:
    def __init__(self):
        self.messages = []

    def _capture(self, *args, **kwargs):
        self.messages.append(" ".join(str(a) for a in args))

    debug = info = warning = error = _capture


class _StubHTTPClient:
    def __init__(self, token=None):
        self.token = token

    async def email_login(self, **kwargs):
        return {
            "code": 1,
            "msg": "ok",
            "data": {"token": FAKE_TOKEN, "user_id": "u1"},
        }

    def set_token(self, token):
        self.token = token

    async def get_user_info(self):
        return {"code": 1, "data": SimpleNamespace(id="u1")}

    async def close(self):
        pass


def _make_adapter():
    a = YunhuUserAdapter.__new__(YunhuUserAdapter)
    a.logger = _CapturingLogger()
    a._user_ids = {}
    a._http_clients = {}
    return a


def test_login_response_log_masks_token(monkeypatch):
    a = _make_adapter()
    monkeypatch.setattr(yh_core, "YunhuHTTPClient", _StubHTTPClient)
    cfg = YunhuUserAccountConfig(email="offline@example.com", password="pw")

    user_id = asyncio.run(a._login_account("default", cfg))

    assert user_id == "u1"
    logs = "\n".join(a.logger.messages)
    assert FAKE_TOKEN not in logs
    # 保留可诊断的非敏感部分
    assert "登录响应" in logs
    assert "'code': 1" in logs


def test_redact_helper_masks_nested_sensitive_keys():
    payload = {
        "code": 1,
        "data": {"token": FAKE_TOKEN, "secret": "s3cret", "password": "pw", "user_id": "u1"},
        "list": [{"token": FAKE_TOKEN}],
    }
    redacted = yh_core._redact_sensitive_fields(payload)
    assert FAKE_TOKEN not in str(redacted)
    assert "s3cret" not in str(redacted)
    assert redacted["data"]["user_id"] == "u1"
    assert redacted["data"]["token"] == "***"
    assert redacted["list"][0]["token"] == "***"
    # 原对象不被修改
    assert payload["data"]["token"] == FAKE_TOKEN