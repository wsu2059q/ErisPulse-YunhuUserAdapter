[English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | [日本語](README.ja.md) | [Русский](README.ru.md)

<div align="center">

<img src=".github/assets/ErisPulseLogo.png" width="180" alt="ErisPulse YunhuUserAdapter" />

# ErisPulse YunhuUserAdapter

**云湖ユーザーアカウント駆動アダプター — 個人アカウントで Bot を動かす。**

<p>
  <a href="./LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License"></a>
  <img src="https://raw.githubusercontent.com/ErisPulse/.github/main/assets/badges/adapter.svg" alt="ErisPulse">
</p>

</div>

---

云湖ユーザーアカウントプロトコルに基づく ErisPulse アダプター。マルチアカウント、WebSocket 常時接続と自動再接続に対応し、テキスト / 画像 / 動画 / ファイル / 音声 / Markdown / HTML / A2UI の完全なメッセージ送受信能力を提供する。

## インストール

```bash
pip install ErisPulse-YunhuUserAdapter
```

## 使用方法

### 基本使用

```python
from ErisPulse.Core import adapter

# アダプターインスタンスを取得
yunhu = adapter.get("yunhu_user")

# テキストメッセージを送信
await yunhu.Send.To("user", "user_id").Text("Hello World!")

# グループチャットへ送信
await yunhu.Send.To("group", "group_id").Text("グループメッセージ")

# 画像を送信
await yunhu.Send.To("group", "group_id").Image("https://example.com/image.jpg")
```

### マルチアカウント使用

```python
from ErisPulse.Core import adapter

yunhu = adapter.get("yunhu_user")

# 指定アカウントで送信
await yunhu.Send.Using("default").To("group", "group_id").Text("デフォルトアカウントからのメッセージ")

# 2 つ目のアカウントで送信
await yunhu.Send.Using("account2").To("user", "user_id").Text("アカウント2からのメッセージ")

# または Account メソッドを使用（Using と同等）
await yunhu.Send.Account("account2").To("group", "group_id").Text("メッセージ内容")
```

### チェーン修飾

```python
# メッセージに返信
await yunhu.Send.To("group", "group_id").Reply("message_id").Text("返信内容")

await yunhu.Send.To("group", "group_id").Reply("message_id").At("user_id").Text("@ユーザーして返信")

# ユーザーアカウントは特殊で、管理者でなくても@全体が可能。
# ここでは「@全体」テキストを送るだけの疑似@全体となる
await yunhu.Send.To("group", "group_id").Reply("message_id").AtAll().Text("@全体して返信")

# ボタンを追加
buttons = [
    [
        {"text": "確認", "actionType": 3, "value": "confirm"},
        {"text": "キャンセル", "actionType": 3, "value": "cancel"}
    ]
]
await yunhu.Send.To("group", "group_id").Buttons(buttons).Text("選択してください")

# 組み合わせ使用
await yunhu.Send.Using("default").To("group", "group_id").Reply("msg_id").Buttons(buttons).Text("返信メッセージ")
```

### メッセージタイプ

```python
# テキストメッセージ
await yunhu.Send.To("user", "user_id").Text("プレーンテキストメッセージ")

# Markdown メッセージ
await yunhu.Send.To("group", "group_id").Markdown("**太字** と *斜体*")

# HTML メッセージ
await yunhu.Send.To("group", "group_id").Html("<b>太字</b> と <i>斜体</i>")

# A2UI メッセージ
await yunhu.Send.To("group", "group_id").A2ui({"type": "card", "content": "..."})

# メッセージを編集
await yunhu.Send.To("group", "group_id").Edit("message_id", "新しい内容")

# メッセージを編集（コンテンツタイプ指定）
await yunhu.Send.To("group", "group_id").Edit("message_id", "新しい内容", content_type="markdown")

# メッセージを撤回
await yunhu.Send.To("group", "group_id").Recall("message_id")

# 以下のメディアメッセージはすべて URL とバイナリの両入力に対応

# 画像メッセージ（URL）
await yunhu.Send.To("group", "group_id").Image("https://example.com/image.jpg")

# 動画メッセージ
await yunhu.Send.To("group", "group_id").Video("https://example.com/video.mp4")

# ファイルメッセージ
await yunhu.Send.To("group", "group_id").File("https://example.com/document.pdf")

# 音声メッセージ
await yunhu.Send.To("group", "group_id").Audio("https://example.com/audio.mp3")

# スタンプメッセージ（URL / スタンプID / バイナリデータ）
await yunhu.Send.To("group", "group_id").Face("https://example.com/sticker.png")
```

### OneBot12 生メッセージ

```python
# OneBot12 形式メッセージセグメントを送信
ob12_message = [
    {"type": "text", "data": {"text": "Hello"}},
    {"type": "image", "data": {"file_id": "image_id"}}
]
await yunhu.Send.To("group", "group_id").Raw_ob12(ob12_message)
```

### フレンド申請処理

云湖ユーザー側 WebSocket はフレンド申請イベントをプッシュしない。アダプターはデフォルトでアカウントごとに申請リストをポーリングし（`poll_friend_requests = true`、間隔 `poll_interval` 秒）、前回スナップショットとの diff を取って、新規出現した申請から標準 request イベントを合成して配信する：

```python
{
    "id": "event_id",
    "time": 1234567890,
    "type": "request",
    "detail_type": "friend",
    "platform": "yunhu_user",
    "self": {
        "platform": "yunhu_user",
        "user_id": "your_user_id"
    },
    "user_id": "applicant_user_id",
    "user_nickname": "申請者ニックネーム",
    "comment": "申請コメント",
    "request_id": "applicant_user_id",  # すなわち申請側 user_id
    "yunhu_user_raw": {...}  # 元の申請エントリ
}
```

イベントハンドラーで申請を承認/拒否（`request_id` は申請側 user_id）：

```python
from ErisPulse.Core.Event import request

@request.on_friend_request()
async def friend_request_handler(event):
    # 申請を承認
    result = await event.approve()
    # または申請を拒否
    # result = await event.reject()
    # アダプターを直接呼び出すことも可能
    # result = await yunhu.Request("applicant_user_id").accept()

    if result.get("status") == "ok":
        print("操作成功")
```

ポーリングが不要ならオフにする（オフ後は手動 API 呼び出しでのみ申請処理可能）：

```toml
[YunhuUserAdapter.accounts.default]
poll_friend_requests = false
poll_interval = 60
```

## 設定

`config.toml` で設定：

```toml
[YunhuUserAdapter]
ws_reconnect_interval = 30
ws_timeout = 70

[YunhuUserAdapter.accounts.default]
# ログイン方式は二者択一：token を直接入力、またはメール+パスワード（両方設定時は token 優先）
email = "your_email@example.com"
password = "your_password"
token = ""
platform = "windows"
device_id = ""
enabled = true
```

### 設定説明

| フィールド | 型 | デフォルト | 説明 |
|------|------|--------|------|
| `ws_reconnect_interval` | int | 30 | WebSocket 再接続間隔（秒） |
| `ws_timeout` | int | 70 | WebSocket タイムアウト（秒） |
| `accounts.<name>.email` | str | "" | ログインメール（token と二者択一） |
| `accounts.<name>.password` | str | "" | ログインパスワード（token と二者択一） |
| `accounts.<name>.token` | str | "" | 直接ログイントークン（メールパスワードと二者択一、設定時は優先。Web 版のリクエストヘッダーから取得可能） |
| `accounts.<name>.platform` | str | "windows" | ログインプラットフォーム |
| `accounts.<name>.device_id` | str | "" | デバイスID（空なら自動生成） |
| `accounts.<name>.poll_friend_requests` | bool | true | フレンド申請をポーリングするか（云湖ユーザー側は申請イベントをプッシュしない） |
| `accounts.<name>.poll_interval` | int | 60 | フレンド申請ポーリング間隔（秒） |
| `accounts.<name>.enabled` | bool | true | 有効にするか |

## イベント監視

```python
from ErisPulse.Core.Event import message, command, notice

# メッセージイベント
@message.on_message()
async def message_handler(event):
    if event["platform"] == "yunhu_user":
        await event.reply("Echo: " + event.get_alt_message())

# コマンド処理
@command("hello", help="挨拶を送る")
async def hello_command(event):
    await event.reply("こんにちは！云湖ユーザーボットです。")
```

## イベント形式

### メッセージイベント

```python
{
    "id": "event_id",
    "time": 1234567890,
    "type": "message",
    "detail_type": "group",  # または "private"
    "platform": "yunhu_user",
    "self": {
        "platform": "yunhu_user",
        "user_id": "your_user_id"
    },
    "message": [
        {"type": "text", "data": {"text": "メッセージ内容"}}
    ],
    "alt_message": "メッセージ内容",
    "user_id": "sender_user_id",
    "user_nickname": "送信者ニックネーム",
    "group_id": "group_id",   # グループメッセージ時に含む
    "yunhu_user_raw": {...},  # 元のイベントデータ
    "yunhu_user_raw_type": "push_message"  # 元のイベントタイプ
}
```

### プラットフォーム固有フィールド

云湖ユーザー固有フィールドはすべて `yunhu_user_` プレフィックスで識別：

- `yunhu_user_raw`：元のイベントデータ（完全な云湖プロトコルデータを含む）
- `yunhu_user_raw_type`：元のイベントタイプ（`push_message`、`edit_message` など）

## API レスポンス形式

アダプターの `call_api` メソッドは OneBot12 準拠のレスポンス形式を返す：

```python
{
    "status": "ok",  # または "failed"
    "retcode": 0,  # 0 が成功、その他はエラーコード
    "data": {...},  # レスポンスデータ
    "message_id": "message_id",  # メッセージID
    "message": "",  # エラー情報（成功時は空）
    "yunhu_user_raw": {...}  # 元のレスポンスデータ
}
```

## イベント処理範囲

アダプターは以下の云湖 WebSocket イベントに対応：

| 元イベントタイプ | OneBot12 タイプ | 説明 |
|-------------|--------------|------|
| `push_message` | `message` | プッシュメッセージ（プライベート・グループチャットを含む） |
| `edit_message` | `notice` | メッセージ編集イベント |
| `file_send_message` | `notice` | スーパーファイル共有イベント |
| `bot_board_message` | `notice` | ボット掲示板設定イベント |

その他のイベントタイプ（`heartbeat_ack`、`draft_input` など）は無視される。

## OneBot12 対応 detail_type

アダプターは云湖メッセージを以下の OneBot12 タイプに変換する：

| OneBot12 detail_type | 云湖 chat_type | 説明 |
|-------------------|---------------|------|
| `private` | 1 | プライベートメッセージ |
| `group` | 2 | グループメッセージ |
| `bot` | 3 | ボットメッセージ |

## 開発状況

- [x] 基本アダプター構造
- [x] マルチアカウント対応（AccountConfigClass 宣言型設定）
- [x] WebSocket 接続とメッセージ受信（sdk.client.ws_connect 使用）
- [x] 自動再接続機構
- [x] イベント変換（OneBot12 形式）
- [x] メッセージ送信（テキスト、画像、動画、ファイル、音声、Markdown、HTML、A2UI、スタンプ）
- [x] チェーン修飾（Reply、Buttons、At、AtAll）
- [x] メッセージ管理（Edit、Recall）
- [x] ユーザーメールログイン
- [x] Raw_ob12 生メッセージ送信
- [x] sdk.client 統一 HTTP クライアント（直接 aiohttp 依存を削除）
- [x] sdk.client.ws_connect 統一 WebSocket クライアント（直接 websockets 依存を削除）

## 謝辞

- [yhchatAPI](https://github.com/yh-Tpdev/yhchatAPI)
- [yh_user_sdk](https://github.com/yyyytawa-org/yh_user_sdk)

## 関連リンク

- [ErisPulse](https://github.com/ErisPulse/ErisPulse)
- [ErisPulse-YunhuAdapter](https://github.com/ErisPulse/ErisPulse-YunhuAdapter)