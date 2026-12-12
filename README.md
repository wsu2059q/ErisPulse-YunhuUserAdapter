[English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | [日本語](README.ja.md) | [Русский](README.ru.md)

<div align="center">

<img src=".github/assets/ErisPulseLogo.png" width="180" alt="ErisPulse YunhuUserAdapter" />

# ErisPulse YunhuUserAdapter

**Yunhu user-account driven adapter — drive a bot with a personal account.**

<p>
  <a href="./LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License"></a>
  <img src="https://raw.githubusercontent.com/ErisPulse/.github/main/assets/badges/adapter.svg" alt="ErisPulse">
</p>

</div>

---

An ErisPulse adapter built on the Yunhu user-account protocol, supporting multiple accounts, persistent WebSocket connections with automatic reconnection, and full message send/receive capabilities for text / image / video / file / voice / Markdown / HTML / A2UI.

## Installation

```bash
pip install ErisPulse-YunhuUserAdapter
```

## Usage

### Basic usage

```python
from ErisPulse.Core import adapter

# Get the adapter instance
yunhu = adapter.get("yunhu_user")

# Send a text message
await yunhu.Send.To("user", "user_id").Text("Hello World!")

# Send to a group chat
await yunhu.Send.To("group", "group_id").Text("Group message")

# Send an image
await yunhu.Send.To("group", "group_id").Image("https://example.com/image.jpg")
```

### Multi-account usage

```python
from ErisPulse.Core import adapter

yunhu = adapter.get("yunhu_user")

# Send using a specific account
await yunhu.Send.Using("default").To("group", "group_id").Text("Message from the default account")

# Send using the second account
await yunhu.Send.Using("account2").To("user", "user_id").Text("Message from account 2")

# Or use the Account method (equivalent to Using)
await yunhu.Send.Account("account2").To("group", "group_id").Text("Message content")
```

### Chainable modifiers

```python
# Reply to a message
await yunhu.Send.To("group", "group_id").Reply("message_id").Text("Reply content")

await yunhu.Send.To("group", "group_id").Reply("message_id").At("user_id").Text("@user and reply")

# Because user accounts are special, @everyone works even without admin rights;
# this only sends an "@everyone" text — a pseudo @everyone
await yunhu.Send.To("group", "group_id").Reply("message_id").AtAll().Text("@everyone and reply")

# Add buttons
buttons = [
    [
        {"text": "Confirm", "actionType": 3, "value": "confirm"},
        {"text": "Cancel", "actionType": 3, "value": "cancel"}
    ]
]
await yunhu.Send.To("group", "group_id").Buttons(buttons).Text("Please choose")

# Combined usage
await yunhu.Send.Using("default").To("group", "group_id").Reply("msg_id").Buttons(buttons).Text("Reply message")
```

### Message types

```python
# Text message
await yunhu.Send.To("user", "user_id").Text("Plain text message")

# Markdown message
await yunhu.Send.To("group", "group_id").Markdown("**bold** and *italic*")

# HTML message
await yunhu.Send.To("group", "group_id").Html("<b>bold</b> and <i>italic</i>")

# A2UI message
await yunhu.Send.To("group", "group_id").A2ui({"type": "card", "content": "..."})

# Edit a message
await yunhu.Send.To("group", "group_id").Edit("message_id", "New content")

# Edit a message (with a content type)
await yunhu.Send.To("group", "group_id").Edit("message_id", "New content", content_type="markdown")

# Recall a message
await yunhu.Send.To("group", "group_id").Recall("message_id")

# All media messages below accept both URLs and binary input

# Image message (URL)
await yunhu.Send.To("group", "group_id").Image("https://example.com/image.jpg")

# Video message
await yunhu.Send.To("group", "group_id").Video("https://example.com/video.mp4")

# File message
await yunhu.Send.To("group", "group_id").File("https://example.com/document.pdf")

# Voice message
await yunhu.Send.To("group", "group_id").Audio("https://example.com/audio.mp3")

# Sticker message (URL, sticker ID, or binary data)
await yunhu.Send.To("group", "group_id").Face("https://example.com/sticker.png")
```

### Raw OneBot12 messages

```python
# Send OneBot12 format message segments
ob12_message = [
    {"type": "text", "data": {"text": "Hello"}},
    {"type": "image", "data": {"file_id": "image_id"}}
]
await yunhu.Send.To("group", "group_id").Raw_ob12(ob12_message)
```

### Friend request handling

The Yunhu user-side WebSocket does not push friend request events. By default the adapter polls the request list per account (`poll_friend_requests = true`, every `poll_interval` seconds), diffs against the previous snapshot, and synthesizes standard request events for newly appeared requests:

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
    "user_nickname": "applicant nickname",
    "comment": "request comment",
    "request_id": "applicant_user_id",  # i.e. the applicant's user_id
    "yunhu_user_raw": {...}  # original request entry
}
```

Approve/reject requests in an event handler (`request_id` is the applicant's user_id):

```python
from ErisPulse.Core.Event import request

@request.on_friend_request()
async def friend_request_handler(event):
    # Approve the request
    result = await event.approve()
    # Or reject the request
    # result = await event.reject()
    # Or call the adapter directly
    # result = await yunhu.Request("applicant_user_id").accept()

    if result.get("status") == "ok":
        print("Operation succeeded")
```

Disable polling when not needed (with polling off, requests can only be handled via manual API calls):

```toml
[YunhuUserAdapter.accounts.default]
poll_friend_requests = false
poll_interval = 60
```

## Configuration

Configure in `config.toml`:

```toml
[YunhuUserAdapter]
ws_reconnect_interval = 30
ws_timeout = 70

[YunhuUserAdapter.accounts.default]
# Choose one login method: fill in token directly, or email + password (token takes precedence when both are set)
email = "your_email@example.com"
password = "your_password"
token = ""
platform = "windows"
device_id = ""
enabled = true
```

### Configuration notes

| Field | Type | Default | Description |
|------|------|--------|------|
| `ws_reconnect_interval` | int | 30 | WebSocket reconnect interval (seconds) |
| `ws_timeout` | int | 70 | WebSocket timeout (seconds) |
| `accounts.<name>.email` | str | "" | Login email (alternative to token) |
| `accounts.<name>.password` | str | "" | Login password (alternative to token) |
| `accounts.<name>.token` | str | "" | Direct login token (alternative to email/password; takes precedence when set; can be captured from the web version's request headers) |
| `accounts.<name>.platform` | str | "windows" | Login platform |
| `accounts.<name>.device_id` | str | "" | Device ID (auto-generated when empty) |
| `accounts.<name>.poll_friend_requests` | bool | true | Whether to poll friend requests (the Yunhu user side does not push request events) |
| `accounts.<name>.poll_interval` | int | 60 | Friend request polling interval (seconds) |
| `accounts.<name>.enabled` | bool | true | Whether enabled |

## Event Listening

```python
from ErisPulse.Core.Event import message, command, notice

# Message events
@message.on_message()
async def message_handler(event):
    if event["platform"] == "yunhu_user":
        await event.reply("Echo: " + event.get_alt_message())

# Command handling
@command("hello", help="Send a greeting")
async def hello_command(event):
    await event.reply("Hello! I am a Yunhu user bot.")
```

## Event Format

### Message events

```python
{
    "id": "event_id",
    "time": 1234567890,
    "type": "message",
    "detail_type": "group",  # or "private"
    "platform": "yunhu_user",
    "self": {
        "platform": "yunhu_user",
        "user_id": "your_user_id"
    },
    "message": [
        {"type": "text", "data": {"text": "message content"}}
    ],
    "alt_message": "message content",
    "user_id": "sender_user_id",
    "user_nickname": "sender nickname",
    "group_id": "group_id",   # present for group messages
    "yunhu_user_raw": {...},  # original event data
    "yunhu_user_raw_type": "push_message"  # original event type
}
```

### Platform-specific fields

All Yunhu user-specific fields are marked with the `yunhu_user_` prefix:

- `yunhu_user_raw`: original event data (contains the complete Yunhu protocol data)
- `yunhu_user_raw_type`: original event type (e.g. `push_message`, `edit_message`, etc.)

## API Response Format

The adapter's `call_api` method returns OneBot12-compliant response format:

```python
{
    "status": "ok",  # or "failed"
    "retcode": 0,  # 0 means success; other values are error codes
    "data": {...},  # response data
    "message_id": "message_id",  # message ID
    "message": "",  # error message (empty on success)
    "yunhu_user_raw": {...}  # original response data
}
```

## Event Handling Scope

The adapter supports the following Yunhu WebSocket events:

| Original event type | OneBot12 type | Description |
|-------------|--------------|------|
| `push_message` | `message` | Pushed messages (private and group chats) |
| `edit_message` | `notice` | Message edit event |
| `file_send_message` | `notice` | Super file share event |
| `bot_board_message` | `notice` | Bot board setting event |

Other event types (such as `heartbeat_ack`, `draft_input`, etc.) are ignored.

## OneBot12 Supported detail_type

The adapter converts Yunhu messages into the following OneBot12 types:

| OneBot12 detail_type | Yunhu chat_type | Description |
|-------------------|---------------|------|
| `private` | 1 | Private message |
| `group` | 2 | Group message |
| `bot` | 3 | Bot message |

## Development Status

- [x] Basic adapter structure
- [x] Multi-account support (AccountConfigClass declarative configuration)
- [x] WebSocket connection and message receiving (via sdk.client.ws_connect)
- [x] Automatic reconnection
- [x] Event conversion (OneBot12 format)
- [x] Message sending (text, image, video, file, voice, Markdown, HTML, A2UI, stickers)
- [x] Chainable modifiers (Reply, Buttons, At, AtAll)
- [x] Message management (Edit, Recall)
- [x] User email login
- [x] Raw_ob12 raw message sending
- [x] sdk.client unified HTTP client (direct aiohttp dependency removed)
- [x] sdk.client.ws_connect unified WebSocket client (direct websockets dependency removed)

## Acknowledgements

- [yhchatAPI](https://github.com/yh-Tpdev/yhchatAPI)
- [yh_user_sdk](https://github.com/yyyytawa-org/yh_user_sdk)

## Related Links

- [ErisPulse](https://github.com/ErisPulse/ErisPulse)
- [ErisPulse-YunhuAdapter](https://github.com/ErisPulse/ErisPulse-YunhuAdapter)