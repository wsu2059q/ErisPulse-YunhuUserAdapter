"""入口点适配器在未注入 sdk 时可直接实例化（兼容矩阵 smoke 契约）。"""

from YunhuUserAdapter import YunhuUserAdapter


def test_instantiate_without_sdk(tmp_path, monkeypatch):
    """构造链路的日志与配置访问不依赖已注入的 sdk。"""
    monkeypatch.chdir(tmp_path)
    adapter = YunhuUserAdapter()
    assert adapter is not None
