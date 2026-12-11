"""配置声明形态契约（离线）：基类归属、默认值、键集合与 i18n 声明。

不读取用户 config、不发起网络请求；仅断言类声明与 dataclass 默认值。
"""

from dataclasses import fields, is_dataclass

from ErisPulse.Core.Bases import BaseConfig, BaseI18n, BotAccountConfig, I18nKey

from YunhuUserAdapter.Core import YunhuUserAdapter

# 已发布账户配置键（含 BotAccountConfig 基础字段），不得改名
ACCOUNT_KEYS = {
    "enabled",
    "name",
    "email",
    "password",
    "token",
    "platform",
    "device_id",
    "poll_friend_requests",
    "poll_interval",
}

# 已发布全局配置键，不得改名
GLOBAL_KEYS = {"ws_reconnect_interval", "ws_timeout"}

# 适配器自有字段（不含基类 enabled/name）的 i18n 键前缀
I18N_PREFIX = "YunhuUserAdapter."

LANGS = {"zh-CN", "zh-TW", "en", "ja", "ru"}


def test_global_config_is_baseconfig_subclass():
    cls = YunhuUserAdapter.ConfigClass
    assert cls is not None
    assert is_dataclass(cls)
    assert issubclass(cls, BaseConfig)


def test_account_config_is_botaccountconfig_subclass():
    cls = YunhuUserAdapter.AccountConfigClass
    assert cls is not None
    assert is_dataclass(cls)
    assert issubclass(cls, BotAccountConfig)


def test_account_defaults_unchanged():
    cfg = YunhuUserAdapter.AccountConfigClass()
    assert cfg.enabled is True
    assert cfg.name == ""
    assert cfg.email == ""
    assert cfg.password == ""
    assert cfg.token == ""
    assert cfg.platform == "windows"
    assert cfg.device_id == ""
    assert cfg.poll_friend_requests is True
    assert cfg.poll_interval == 60


def test_global_defaults_unchanged():
    cfg = YunhuUserAdapter.ConfigClass()
    assert cfg.ws_reconnect_interval == 30
    assert cfg.ws_timeout == 70


def test_config_key_sets_unchanged():
    account_names = {f.name for f in fields(YunhuUserAdapter.AccountConfigClass)}
    global_names = {f.name for f in fields(YunhuUserAdapter.ConfigClass)}
    assert account_names == ACCOUNT_KEYS
    assert global_names == GLOBAL_KEYS
    assert not any(n.startswith("_") for n in account_names | global_names)


def test_i18n_class_covers_adapter_fields_in_five_languages():
    i18n_cls = YunhuUserAdapter.I18nClass
    assert i18n_cls is not None
    assert issubclass(i18n_cls, BaseI18n)

    own_account_fields = ACCOUNT_KEYS - {"enabled", "name"}
    for name in own_account_fields | GLOBAL_KEYS:
        key_obj = getattr(i18n_cls, name, None)
        assert isinstance(key_obj, I18nKey), f"I18nClass 缺少键 {name}"
        assert set(key_obj.translations) == LANGS, f"{name} 五语言不全"


def test_field_descriptions_use_registered_i18n_keys():
    own_account_fields = ACCOUNT_KEYS - {"enabled", "name"}
    for cls, names in (
        (YunhuUserAdapter.AccountConfigClass, own_account_fields),
        (YunhuUserAdapter.ConfigClass, GLOBAL_KEYS),
    ):
        for f in fields(cls):
            if f.name not in names:
                continue
            desc = f.metadata.get("description")
            assert isinstance(desc, dict), f"{f.name} description 应为 i18n 字典"
            assert desc.get("i18n") == I18N_PREFIX + f.name
            assert desc.get("default"), f"{f.name} 缺少兜底文本"