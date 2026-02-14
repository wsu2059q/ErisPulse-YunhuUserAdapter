[English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | [日本語](README.ja.md) | [Русский](README.ru.md)

<div align="center">

<img src=".github/assets/ErisPulseLogo.png" width="180" alt="ErisPulse YunhuUserAdapter" />

# ErisPulse YunhuUserAdapter

**雲湖用戶帳戶驅動適配器 —— 用個人帳戶驅動 Bot。**

基於雲湖用戶帳戶協定實現的 ErisPulse 適配器，支援多帳戶、WebSocket 長連線與自動重連，提供文本 / 圖片 / 視訊 / 文件 / 語音 / Markdown / HTML / A2UI 等完整訊息收發能力。

<p>
  <a href="./LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License"></a>
  <img src="https://raw.githubusercontent.com/ErisPulse/.github/main/assets/badges/adapter.svg" alt="ErisPulse">
</p>

</div>

---

## 安裝

```bash
pip install ErisPulse-YunhuUserAdapter
```

## 使用方法

### 基礎使用

```python
from ErisPulse.Core import adapter

# 獲取適配器實例
yunhu = adapter.get("yunhu_user")

# 發送文本訊息
await yunhu.Send.To("user", "user_id").Text("Hello World!")

# 發送到群聊
await yunhu.Send.To("group", "group_id").Text("群訊息")

# 發送圖片
await yunhu.Send.To("group", "group_id").Image("https://example.com/image.jpg")
```

### 多帳戶使用

```python
from ErisPulse.Core import adapter

yunhu = adapter.get("yunhu_user")

# 使用指定帳戶發送訊息
await yunhu.Send.Using("default").To("group", "group_id").Text("來自預設帳戶的訊息")

# 使用第二個帳戶發送訊息
await yunhu.Send.Using("account2").To("user", "user_id").Text("來自帳戶2的訊息")

# 或者使用 Account 方法（與 Using 等效）
await yunhu.Send.Account("account2").To("group", "group_id").Text("訊息內容")
```

### 鏈式修飾

```python
# 回覆訊息
await yunhu.Send.To("group", "group_id").Reply("message_id").Text("回覆內容")

await yunhu.Send.To("group", "group_id").Reply("message_id").At("user_id").Text("@用戶並回覆")

# 因為用戶帳戶較為特殊，即便你不是管理員，也可以@全體 故這裡只會發送一個艾特全體的文本
# 這是一個偽@全體
await yunhu.Send.To("group", "group_id").Reply("message_id").AtAll().Text("@全體並回覆")

# 添加按鈕
buttons = [
    [
        {"text": "確認", "actionType": 3, "value": "confirm"},
        {"text": "取消", "actionType": 3, "value": "cancel"}
    ]
]
await yunhu.Send.To("group", "group_id").Buttons(buttons).Text("請選擇")

# 組合使用
await yunhu.Send.Using("default").To("group", "group_id").Reply("msg_id").Buttons(buttons).Text("回覆訊息")
```

### 訊息類型

```python
# 文本訊息
await yunhu.Send.To("user", "user_id").Text("純文本訊息")

# Markdown 訊息
await yunhu.Send.To("group", "group_id").Markdown("**粗體** 和 *斜體*")

# HTML 訊息
await yunhu.Send.To("group", "group_id").Html("<b>加粗</b> 和 <i>斜體</i>")

# A2UI 訊息
await yunhu.Send.To("group", "group_id").A2ui({"type": "card", "content": "..."})

# 編輯訊息
await yunhu.Send.To("group", "group_id").Edit("message_id", "新內容")

# 編輯訊息（指定內容類型）
await yunhu.Send.To("group", "group_id").Edit("message_id", "新內容", content_type="markdown")

# 撤回訊息
await yunhu.Send.To("group", "group_id").Recall("message_id")

# 以下媒體訊息均支援URL和二進制傳入

# 圖片訊息（URL）
await yunhu.Send.To("group", "group_id").Image("https://example.com/image.jpg")

# 視訊訊息
await yunhu.Send.To("group", "group_id").Video("https://example.com/video.mp4")

# 文件訊息
await yunhu.Send.To("group", "group_id").File("https://example.com/document.pdf")

# 語音訊息
await yunhu.Send.To("group", "group_id").Audio("https://example.com/audio.mp3")

# 表情訊息（URL 或 表情ID 或 二進制資料）
await yunhu.Send.To("group", "group_id").Face("https://example.com/sticker.png")
```

### OneBot12 原始訊息

```python
# 發送 OneBot12 格式訊息段
ob12_message = [
    {"type": "text", "data": {"text": "Hello"}},
    {"type": "image", "data": {"file_id": "image_id"}}
]
await yunhu.Send.To("group", "group_id").Raw_ob12(ob12_message)
```

### 好友申請處理

雲湖用戶端 WebSocket 不推送好友申請事件，適配器預設按帳戶輪詢申請列表（`poll_friend_requests = true`，間隔 `poll_interval` 秒），對上次快照做 diff 後，為新出現的申請合成標準 request 事件並分發：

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
    "user_nickname": "申請者暱稱",
    "comment": "申請附言",
    "request_id": "applicant_user_id",  # 即申請方 user_id
    "yunhu_user_raw": {...}  # 原始申請條目
}
```

在事件處理器中同意/拒絕申請（`request_id` 即申請方 user_id）：

```python
from ErisPulse.Core.Event import request

@request.on_friend_request()
async def friend_request_handler(event):
    # 同意申請
    result = await event.approve()
    # 或拒絕申請
    # result = await event.reject()
    # 也可直接呼叫適配器
    # result = await yunhu.Request("applicant_user_id").accept()

    if result.get("status") == "ok":
        print("操作成功")
```

不需要輪詢時關閉（關閉後僅可手動呼叫 API 處理申請）：

```toml
[YunhuUserAdapter.accounts.default]
poll_friend_requests = false
poll_interval = 60
```

## 配置

在 `config.toml` 中配置：

```toml
[YunhuUserAdapter]
ws_reconnect_interval = 30
ws_timeout = 70

[YunhuUserAdapter.accounts.default]
# 登入方式二選一：直接填 token，或填郵箱+密碼（兩者同時配置時優先使用 token）
email = "your_email@example.com"
password = "your_password"
token = ""
platform = "windows"
device_id = ""
enabled = true
```

### 配置說明

| 欄位 | 類型 | 預設值 | 說明 |
|------|------|--------|------|
| `ws_reconnect_interval` | int | 30 | WebSocket 重連間隔（秒） |
| `ws_timeout` | int | 70 | WebSocket 超時時間（秒） |
| `accounts.<name>.email` | str | "" | 登入郵箱（與 token 二選一） |
| `accounts.<name>.password` | str | "" | 登入密碼（與 token 二選一） |
| `accounts.<name>.token` | str | "" | 直接登入 token（與郵箱密碼二選一，配置後優先使用；可從網頁版抓包請求頭獲取） |
| `accounts.<name>.platform` | str | "windows" | 登入平台 |
| `accounts.<name>.device_id` | str | "" | 設備ID（留空自動生成） |
| `accounts.<name>.poll_friend_requests` | bool | true | 是否輪詢好友申請（雲湖用戶端不推送申請事件） |
| `accounts.<name>.poll_interval` | int | 60 | 好友申請輪詢間隔（秒） |
| `accounts.<name>.enabled` | bool | true | 是否啟用 |

## 事件監聽

```python
from ErisPulse.Core.Event import message, command, notice

# 訊息事件
@message.on_message()
async def message_handler(event):
    if event["platform"] == "yunhu_user":
        await event.reply("Echo: " + event.get_alt_message())

# 命令處理
@command("hello", help="發送問候")
async def hello_command(event):
    await event.reply("你好！我是雲湖用戶機器人。")
```

## 事件格式

### 訊息事件

```python
{
    "id": "event_id",
    "time": 1234567890,
    "type": "message",
    "detail_type": "group",  # 或 "private"
    "platform": "yunhu_user",
    "self": {
        "platform": "yunhu_user",
        "user_id": "your_user_id"
    },
    "message": [
        {"type": "text", "data": {"text": "訊息內容"}}
    ],
    "alt_message": "訊息內容",
    "user_id": "sender_user_id",
    "user_nickname": "發送者暱稱",
    "group_id": "group_id",   # 群訊息時包含
    "yunhu_user_raw": {...},  # 原始事件資料
    "yunhu_user_raw_type": "push_message"  # 原始事件類型
}
```

### 平台特有欄位

所有雲湖用戶特有欄位都以 `yunhu_user_` 前綴標識：

- `yunhu_user_raw`: 原始事件資料（包含完整的雲湖協定資料）
- `yunhu_user_raw_type`: 原始事件類型（如 `push_message`、`edit_message` 等）

## API 響應格式

適配器的 `call_api` 方法返回符合 OneBot12 的響應格式：

```python
{
    "status": "ok",  # 或 "failed"
    "retcode": 0,  # 0 表示成功，其他為錯誤碼
    "data": {...},  # 響應資料
    "message_id": "message_id",  # 訊息ID
    "message": "",  # 錯誤資訊（成功時為空）
    "yunhu_user_raw": {...}  # 原始響應資料
}
```

## 事件處理範圍

適配器支援了以下雲湖 WebSocket 事件：

| 原始事件類型 | OneBot12 類型 | 說明 |
|-------------|--------------|------|
| `push_message` | `message` | 推送訊息（包括私聊、群聊）|
| `edit_message` | `notice` | 訊息編輯事件 |
| `file_send_message` | `notice` | 超級文件分享事件 |
| `bot_board_message` | `notice` | 機器人公告設定事件 |

其他事件類型（如 `heartbeat_ack`、`draft_input` 等）會被忽略。

## OneBot12 支援的 detail_type

適配器將雲湖訊息轉換為以下 OneBot12 類型：

| OneBot12 detail_type | 雲湖 chat_type | 說明 |
|-------------------|---------------|------|
| `private` | 1 | 私聊訊息 |
| `group` | 2 | 群聊訊息 |
| `bot` | 3 | 機器人訊息 |

## 開發狀態

- [x] 基礎適配器結構
- [x] 多帳戶支援（AccountConfigClass 聲明式配置）
- [x] WebSocket 連線和訊息接收（使用 sdk.client.ws_connect）
- [x] 自動重連機制
- [x] 事件轉換（OneBot12 格式）
- [x] 訊息發送（文本、圖片、視訊、文件、語音、Markdown、HTML、A2UI、表情）
- [x] 鏈式修飾（Reply、Buttons、At、AtAll）
- [x] 訊息管理（Edit、Recall）
- [x] 用戶郵箱登入
- [x] Raw_ob12 原始訊息發送
- [x] sdk.client 統一 HTTP 客戶端（移除直接 aiohttp 依賴）
- [x] sdk.client.ws_connect 統一 WebSocket 客戶端（移除直接 websockets 依賴）

## 致謝

- [yhchatAPI](https://github.com/yh-Tpdev/yhchatAPI)
- [yh_user_sdk](https://github.com/yyyytawa-org/yh_user_sdk)

## 相關連結

- [ErisPulse](https://github.com/ErisPulse/ErisPulse)
- [ErisPulse-YunhuAdapter](https://github.com/ErisPulse/ErisPulse-YunhuAdapter)
