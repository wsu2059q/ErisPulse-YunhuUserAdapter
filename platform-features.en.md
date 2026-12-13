[English](platform-features.en.md) | [简体中文](platform-features.md) | [繁體中文](platform-features.zh-TW.md) | [日本語](platform-features.ja.md) | [Русский](platform-features.ru.md)

# Yunhu User Platform Features

YunhuUserAdapter is an adapter built on the Yunhu user-account protocol. It logs in with a user email account, receives events over WebSocket, and provides unified event handling and message operation interfaces.

---

## Document Info

- Module version: 4.7.0
- Maintainer: wsu2059
- Last updated: 2026-12-13

## Basic Info

- Platform overview: Yunhu is an enterprise-grade instant messaging platform; this adapter interacts with it via a **user account** (not a bot account)
- Adapter name: YunhuUserAdapter
- Multi-account support: multiple user accounts can be identified by account name and configured
- Chainable modifier support: supports chainable modifier methods such as `.Reply()`
- OneBot12 compatibility: supports sending messages in OneBot12 format
- Communication: token obtained via email login; events received over WebSocket; messages sent via HTTP + Protobuf
- Session types: private chat (user), group chat (group), bot session (chat_type=3, mapped to `private` since 4.6.1)

## v5 Paradigm Update (4.2.0)

- **BaseConverter inheritance**; **spawn_background task ownership** (WS listener task)
- **Full user API set** (based on yhchatAPI full.proto / v1 endpoints, protobuf over HTTP):
  - User: get_user / edit_nickname / edit_avatar
  - Friends: address book / request list / apply / agree / ignore / delete
  - Groups: group info / member list / create / dismiss / invite / remove / gag / bot list
  - Conversations: conversation list; messages: list / recall / button report
- **Framework soft dependency**: runtime detection of ErisPulse>=2.7.1 with a notice; version log printed at startup

## v4.7.0 Protocol and Contract Upgrade

- **Request bodies aligned with the yhchatAPI docs**: `friend/apply` → `{chatId, chatType, remark}`; `agree-apply`/`ignore-apply` → `{id, agree/ignore}`; `delete-friend` → `{chatId, chatType}`; `group/invite` per member `{chatId, chatType, groupId}`; `gag-member` → `gag`
- **Friend request request_id**: synthesized events now use the platform request ID (user_id resolution kept as fallback); `Request.accept/reject` works end to end
- **WS login platform**: values normalized (`mac`→`macos`, `web`→`Web`, added `fuchsia`)
- **WS events**: `blocked_message`, `bot_board_message_dismiss`, `invite_apply`, `live_*`, `risk_warning`, `group_live_invite_add`, generic signaling (new/bye/offer/answer/candidate/leave/keepalive)
- **Message fields**: inbound @ (Content `at`), `post_image_url`, `video_duration`, `live_*`; send response adds `sequence` / `live_join_token`
- **Standard actions**: added `get_user_info`, `get_friend_list`, `get_group_list`, `get_group_member_info`, `set_group_name`, `upload_file`, `get_file`; `get_group_info` / `get_group_member_list` now return normalized data
- **Endpoint extensions**: message delete/forward/A2UI report/pic list/download record, full group-tag suite, group msg-type limit/edit-group/remove-bot/agree-invite/instruction-list/live-room, conversation read/sort/remove, friend no-notify/delete-request, online devices/device offline/logout/profile/remarks/ban appeal

## Integrated Platform Feature List

### Event receiving (WebSocket, protobuf encoding)

| WS cmd | Event | Description |
|--------|------|------|
| `push_message` | `message` | Private/group/bot session messages (text/HTML/Markdown/image/video/voice/file/sticker/form/post/sticker/button/A2UI) |
| `blocked_message` | `notice` (`yunhu_user_blocked_message`) | Blocked/banned message push |
| `edit_message` | `notice` (`message_edit`) | Message edit notification |
| `file_send_message` | `notice` (`yunhu_user_file_send`) | Super file share (official FileSend schema) |
| `bot_board_message` | `notice` (`yunhu_user_bot_board`) | Bot board (action=set) |
| `bot_board_message_dismiss` | `notice` (`yunhu_user_bot_board`) | Bot board dismiss (action=dismiss) |
| `invite_apply` | `notice` (`yunhu_user_invite_apply`) | Someone invited me (status only) |
| `live_*` | `notice` (`yunhu_user_live`) | Audio/video call events |
| `risk_warning` | `notice` (`yunhu_user_risk_warning`) | Risk warning |
| `group_live_invite_add` | `notice` (`yunhu_user_live_invite`) | Group voice invite |
| `new`/`bye`/`offer`/`answer`/`candidate`/`leave`/`keepalive` | `notice` (`yunhu_user_signal`) | Generic signaling |

### Api DSL method mapping (YunhuHTTPClient → user API v1 endpoints)

| Category | Api method | Endpoint | Description |
|------|---------|------|------|
| Account | `get_self_info()` | `/user/info` | Logged-in user info (nickname/avatar/user_id) |
| User | `get_user(user_id)` | `/user/get-user` | User details |
| User | `edit_nickname(nickname)` | `/user/edit-nickname` | Change own nickname |
| User | `edit_avatar(url)` | `/user/edit-avatar` | Change own avatar |
| Friends | `get_friend_address_book(md5)` | `/friend/address-book-list` | Address book (cursor pagination) |
| Friends | `get_friend_requests()` | `/friend/request-list` | Friend/group join request list |
| Friends | `get_friend_list()` | `/friend/address-book-list` | Standard action: friend list (chat_type=1) |
| Friends | `friend_apply(user_id, desc, chat_type=1)` | `/friend/apply` | Apply to add (chatId/chatType/remark) |
| Friends | `friend_agree_apply(id)` / `friend_handle_apply(id, agree)` | `/friend/agree-apply` | Handle a request by platform request ID (user_id resolution kept) |
| Friends | `friend_ignore_apply(id)` / `friend_ignore_apply_by_id(id)` | `/friend/ignore-apply` | Ignore a request |
| Friends | `friend_delete(user_id, chat_type=1)` | `/friend/delete-friend` | Delete a friend/group/bot |
| Groups | `get_group_info(group_id)` | `/group/info` | Group info |
| Groups | `get_group_member_list(group_id)` | `/group/list-member` | Group member list (keyword supported) |
| Groups | `create_group(name, ...)` | `/group/create-group` | Create a group |
| Groups | `dismiss_group(group_id)` | `/group/dismiss-group` | Dismiss a group |
| Groups | `get_group_list()` | `/friend/address-book-list` | Standard action: group list (chat_type=2) |
| Groups | `get_group_member_info(group_id, user_id)` | `/group/list-member` | Standard action: single member |
| Groups | `group_invite(group_id, user_ids, chat_type=1)` | `/group/invite` | Invite into a group (per member) |
| Groups | `group_remove_member(group_id, user_id)` | `/group/remove-member` | Remove a group member |
| Groups | `group_gag_member(group_id, user_id, seconds)` | `/group/gag-member` | Gag a group member (field `gag`, 0=lift) |
| Groups | `get_group_bot_list(group_id)` | `/group/bot-list` | Bot list in a group |
| Conversations | `get_conversation_list(md5)` | `/conversation/list` | Conversation list (cursor pagination) |
| Messages | `get_message_list(chat_id, chat_type, ...)` | `/msg/list-message` | Message list (pagination variants in the HTTP client) |
| Messages | `delete_message(msg_id, chat_id, chat_type)` | `/msg/recall-msg` | Recall a message (batch recall in the HTTP client) |
| Messages | `button_report(...)` | `/msg/button-report` | Button click report |
| Meta actions | `get_status` / `get_version` / `get_supported_actions` | - | Running status/version/supported actions |

### Not yet integrated (endpoints known, full.proto messages complete, extensible on demand)

- User: verification-code login, medals, gold-bean records, phone/email binding, notification settings, user data storage
- Friends: do-not-disturb (no-notify), delete request records
- Groups: command list, categories, recommendations, live rooms, edit group info/group nickname/keywords, auto-approve joins, group file limits, event SSE
- Conversations: pin/sort/delete, do-not-disturb
- Messages: forward, A2UI submit, message list image retrieval, file download records
- Group tags: list / relate / relate-cancel / create / edit / delete / members (endpoints `/group-tag/*`)

> Extension approach: add methods to `YunhuHTTPClient` following the existing pattern (the generic `_proto_request` / `_json_request` wrappers), then expose them on the `Api` class. Endpoint and message definitions: see `yhchatAPI/src/api/v1/*.md` and `yhchatAPI/src/full.proto`.

### User API examples

```python
from ErisPulse import sdk
yunhu_user = sdk.adapter.get("yunhu_user")

result = await yunhu_user.Api.get_self_info()
result = await yunhu_user.Api.get_friend_requests()          # Friend request list
await yunhu_user.Api.friend_agree_apply(user_id)             # Accept a friend request
result = await yunhu_user.Api.get_group_member_list(group_id)
result = await yunhu_user.Api.get_conversation_list()        # Conversation list
await yunhu_user.Api.delete_message(msg_id, chat_id, chat_type)  # Recall
```

## Friend Request Handling (new in 4.6.0)

The Yunhu user-side WebSocket **does not push friend request events**. By default the adapter polls the request list and synthesizes standard request events (following the request action specification):

- **Account configuration**: `poll_friend_requests = true` (on by default), `poll_interval = 60` (polling interval in seconds, minimum 5); set to `false` to disable polling
- **Polling logic**: fetch `/friend/request-list` at the interval, diff out **new requests**, and synthesize standard request events:
  - `type="request"`, `detail_type="friend"`
  - `request_id` = **platform request ID** (applicant user_id resolution kept as fallback)
  - `user_id` = applicant user_id; `user_nickname` / `comment` come from the request profile; the original entry is kept in `yunhu_user_raw`
- **Event deduplication**: already-processed requests do not produce duplicate events

### Module-side approval (event approach)

```python
from ErisPulse.Core.Event import request

@request.on_friend_request()
async def handle_friend_request(event):
    if event.get("platform") != "yunhu_user":
        return

    applicant = event.get("user_id")
    nickname = event.get("user_nickname", "")
    comment = event.get("comment", "")
    print(f"Friend request: {nickname}({applicant}) comment: {comment}")

    # Accept the friend request (accept = agree to friend)
    await event.approve()
    # Or ignore the request (reject = ignore)
    # await event.reject()
```

### Calling the adapter directly (Request DSL)

```python
from ErisPulse.Core import adapter
yunhu_user = adapter.get("yunhu_user")

# request_id is the applicant's user_id
await yunhu_user.Request("applicant_user_id").accept()   # accept = agree to friend
await yunhu_user.Request("applicant_user_id").reject()   # reject = ignore the request

# Multi-account: approve via a specific account
await yunhu_user.Request("applicant_user_id").Using("default").accept()
```

> `accept()` internally calls `/friend/agree-apply`; `reject()` calls `/friend/ignore-apply`; both return standard responses (`status` / `retcode` / `message` / `yunhu_user_raw`).

## Standardization Alignment (4.6.1)

Response structures and error codes follow the API response specification.

### Standard responses

All 20 Api DSL methods return standard responses uniformly: `status` / `retcode` / `data` / `message_id` / `message`; platform raw data is present both in `data` and in top-level `yunhu_user_raw`. The raw data of `get_self_info` has moved to the response's top-level `yunhu_user_raw`.

### Error code specification

| retcode | Meaning | Description |
|---------|------|------|
| 0 | Success | — |
| 33001 | Network error | HTTP/WS connection-class exceptions |
| 34100 | Platform failure | The Yunhu user side returned failure; the original response is kept in `yunhu_user_raw` |
| 10002 | Unsupported | Standard actions with no corresponding platform capability |
| 10003 | Parameter error | Missing request_id, no available account, etc. |

### Event field corrections

- **`chat_type=3` (bot session) is mapped to `private`** (the former `"bot"` is a non-standard receive type; the original chat_type is kept in `yunhu_user_raw`)
- **`edit_message` event ids get an `edit:` prefix**: they no longer share ids with create events and get swallowed by downstream deduplication
- **`message_id` is always present**: empty-string fallback when missing
- **Event `time` uses the message's own timestamp** (seconds), no longer uniformly the adapter's processing moment

### Accounts and multi-account

- `call_api` supports dual-compatible account fields: `account_id` (standard name) / `_account_id` (legacy name); the framework ApiDSL (`Api.Using(...)`) adapts automatically
- `Send` reads `send_context` (event account fallback): when `Send` is called from an event context, it defaults to the originating account
- For event replies, prefer `event.reply()` directly; it routes automatically to the accepting account

---

## Supported Send Message Types

All send methods use chainable syntax, for example:
```python
from ErisPulse.Core import adapter
yunhu_user = adapter.get("yunhu_user")

await yunhu_user.Send.To("user", user_id).Text("Hello World!")
```

Supported send types:
- `.Text(text: str, buttons: Optional[List] = None)`: send a plain text message.
- `.Html(html: str, buttons: Optional[List] = None)`: send an HTML message.
- `.Markdown(markdown: str, buttons: Optional[List] = None)`: send a Markdown message.
- `.MergeForward(nodes, title="合并聊天记录")`: send a merged forward message (default title is the literal "合并聊天记录", i.e. "merged chat history"; rendered as a collapsible `<details>` HTML card, sent via the msg_type=8 HTML channel).
- `.Image(file: Union[str, bytes], buttons: Optional[List] = None)`: send an image message; supports URL, local path, or binary data.
- `.Video(file: Union[str, bytes], buttons: Optional[List] = None)`: send a video message; supports URL, local path, or binary data.
- `.Audio(file: Union[str, bytes], buttons: Optional[List] = None)`: send a voice message; supports URL, local path, or binary data; audio duration detected automatically.
- `.Voice(file: Union[str, bytes], buttons: Optional[List] = None)`: alias of `.Audio()`.
- `.File(file: Union[str, bytes], file_name: Optional[str] = None, buttons: Optional[List] = None)`: send a file message; supports URL, local path, or binary data.
- `.Face(file: Union[str, bytes], buttons: Optional[List] = None)`: send a sticker message; supports sticker ID, sticker URL, or binary image data.
- `.A2ui(a2ui_data: Union[str, Dict, List], buttons: Optional[List] = None)`: send an A2UI message (message type 14); the A2UI JSON data is placed into the text field for sending.
- `.Edit(msg_id: str, text: str, content_type: str = "text")`: edit an existing message.
- `.Recall(msg_id: str)`: recall a message.
- `.Raw_ob12(message: Union[List, Dict])`: send a message in OneBot12 format.

### Media file handling

All media types (image, video, audio, file) support the following input forms:
- **URL**: `"https://example.com/image.jpg"` — downloaded automatically, then uploaded
- **Local path**: `"/path/to/file.jpg"` — read automatically, then uploaded
- **Binary data**: `open("file.jpg", "rb").read()` — uploaded directly

Media files are uploaded automatically to Qiniu cloud storage, with the following features:
- File type and MIME detected automatically via the `filetype` library
- File size computed automatically
- Audio duration detected automatically (MP3, MP4/M4A formats supported)

### Button parameter notes

The `buttons` parameter is a nested list describing button layout and behavior. Each button object contains:

| Field | Type | Required | Description |
|--------------|--------|----------|----------------------------------------------------------------------|
| `text` | string | Yes | Text on the button |
| `actionType` | int | Yes | Action type:<br>`1`: jump to URL<br>`2`: copy<br>`3`: click report |
| `url` | string | No | Used when `actionType=1`; the target URL to jump to |
| `value` | string | No | When `actionType=2`, this value is copied to the clipboard<br>When `actionType=3`, this value is sent to the subscriber |

Example:
```python
buttons = [
    [
        {"text": "Copy", "actionType": 2, "value": "xxxx"},
        {"text": "Click to jump", "actionType": 1, "url": "http://www.baidu.com"},
        {"text": "Report event", "actionType": 3, "value": "xxxxx"}
    ]
]
await yunhu_user.Send.To("user", user_id).Buttons(buttons).Text("Message with buttons")
```

### Chainable modifier methods (composable)

Chainable modifier methods return `self`, support chaining, and must be called before the final send method:

- `.Reply(message_id: str)`: reply to a specific message.
- `.At(user_id: str)`: @ a specific user (text form @user_id).
- `.AtAll()`: @ everyone (pseudo @everyone; sends an @all text).
- `.Buttons(buttons: List)`: add buttons.

> **Note:** because user accounts are special, @everyone works even without admin rights, but `AtAll()` here only sends an "@everyone" text — a pseudo @everyone.

### Chaining examples

```python
# Basic send
await yunhu_user.Send.To("user", user_id).Text("Hello")

# Reply to a message
await yunhu_user.Send.To("group", group_id).Reply(msg_id).Text("Reply message")

# Reply + buttons
await yunhu_user.Send.To("group", group_id).Reply(msg_id).Buttons(buttons).Text("Message with reply and buttons")

# Specific account + reply + buttons
await yunhu_user.Send.Using("default").To("group", group_id).Reply(msg_id).Buttons(buttons).Text("Full chain call")
```

### OneBot12 message support

The adapter supports sending messages in OneBot12 format for cross-platform message compatibility:

- `.Raw_ob12(message: List[Dict], **kwargs)`: send a message in OneBot12 format.

```python
# Send a OneBot12 format message
ob12_msg = [{"type": "text", "data": {"text": "Hello"}}]
await yunhu_user.Send.To("user", user_id).Raw_ob12(ob12_msg)

# Combined with chainable modifiers
ob12_msg = [{"type": "text", "data": {"text": "Reply message"}}]
await yunhu_user.Send.To("group", group_id).Reply(msg_id).Raw_ob12(ob12_msg)
```

Raw_ob12 automatically groups mixed message segments:
- `text` and `mention` types can be merged into one group for sending
- `image`, `video`, `audio`, `file`, `face`, `markdown`, `html`, `a2ui`, etc. each form their own group
- `reply` can attach to any group

## Send Method Return Values

All send methods return a Task object that can be awaited directly for the send result. Results follow the ErisPulse adapter standardized return specification:

```python
{
    "status": "ok",           // Execution status
    "retcode": 0,             // Return code
    "data": {...},            // Response data
    "message_id": "123456",   // Message ID
    "message": "",            // Error message
    "yunhu_user_raw": {...}   // Original response data
}
```

## Platform-Specific Event Types

Check `platform == "yunhu_user"` before using these platform features.

### Key differences

1. Platform-specific event types:
    - Super file share: `yunhu_user_file_send`
    - Bot board: `yunhu_user_bot_board`
    - Message edit notification: `message_edit`
    - Message delete notification: `message_delete` (recall)
2. Platform-specific message segment types:
    - Form segment: `yunhu_user_form`
    - Post segment: `yunhu_user_post`
    - Sticker segment: `yunhu_user_sticker`
    - Button segment: `yunhu_user_button`
    - A2UI segment: `a2ui`
3. Extension fields:
    - All platform-specific fields are marked with the `yunhu_user_` prefix
    - Raw data is kept in the `yunhu_user_raw` field
    - The original event type is recorded in the `yunhu_user_raw_type` field
    - In private chats, `self.user_id` is the currently logged-in user ID

### Supported original event types

| Original event type | OneBot12 type | Description |
|-------------|--------------|------|
| `push_message` | `message` | Pushed messages (private, group, bot sessions) |
| `edit_message` | `notice` (`message_edit`) | Message edit event |
| `file_send_message` | `notice` (`yunhu_user_file_send`) | Super file share event |
| `bot_board_message` | `notice` (`yunhu_user_bot_board`) | Bot board event |

> Other event types (such as `heartbeat_ack`, `draft_input`, `stream_message`, etc.) are ignored.

### OneBot12 supported detail_type

| OneBot12 detail_type | Yunhu chat_type | Description |
|---------------------|---------------|------|
| `private` | 1 | Private message |
| `group` | 2 | Group message |
| `private` | 3 | Bot session (mapped to `private` since 4.6.1; the former `"bot"` is non-standard; the original chat_type is kept in `yunhu_user_raw`) |

### Message event example

```python
{
    "id": "event_id",
    "time": 1234567890,
    "type": "message",
    "detail_type": "group",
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
    "group_id": "group_id",
    "message_id": "msg_id",
    "yunhu_user_raw": {...},
    "yunhu_user_raw_type": "push_message"
}
```

### Message edit notification example

```python
{
    "type": "notice",
    "detail_type": "message_edit",
    "platform": "yunhu_user",
    "self": {
        "platform": "yunhu_user",
        "user_id": "your_user_id"
    },
    "message_id": "msg_id",
    "user_id": "sender_user_id",
    "user_nickname": "sender nickname",
    "edit_time": 1234567890,
    "group_id": "group_id",
    "yunhu_user_raw": {...},
    "yunhu_user_raw_type": "edit_message"
}
```

### Super file share event example

```python
{
    "type": "notice",
    "detail_type": "yunhu_user_file_send",
    "platform": "yunhu_user",
    "self": {
        "platform": "yunhu_user",
        "user_id": "your_user_id"
    },
    "user_id": "send_user_id",
    "user_nickname": "",
    "yunhu_user_file_send": {
        "send_user_id": "sender ID",
        "user_id": "recipient user ID",
        "send_type": "send type",
        "data": "file data"
    },
    "yunhu_user_raw": {...},
    "yunhu_user_raw_type": "file_send_message"
}
```

### Bot board event example

```python
{
    "type": "notice",
    "detail_type": "yunhu_user_bot_board",
    "platform": "yunhu_user",
    "self": {
        "platform": "yunhu_user",
        "user_id": "your_user_id"
    },
    "bot_id": "bot_id",
    "bot_name": "bot name",
    "yunhu_user_bot_board": {
        "bot_id": "bot_id",
        "chat_id": "chat_id",
        "chat_type": 1,
        "content": "board content",
        "content_type": 1,
        "last_update_time": 1234567890
    },
    "yunhu_user_raw": {...},
    "yunhu_user_raw_type": "bot_board_message"
}
```

### Event handling example

```python
from ErisPulse.Core.Event import message, notice

@message.on_message()
async def handle_yunhu_user_message(event):
    """Handle Yunhu user messages"""
    if event.get("platform") != "yunhu_user":
        return
    
    user_id = event.get("user_id", "")
    user_nickname = event.get("user_nickname", "")
    alt_message = event.get("alt_message", "")
    
    print(f"User {user_nickname}({user_id}): {alt_message}")
    
    # Check for platform-specific segment types
    for segment in event.get("message", []):
        seg_type = segment.get("type", "")
        
        if seg_type == "yunhu_user_form":
            form_data = segment["data"]["form"]
            print(f"Form message received: {form_data}")
        
        elif seg_type == "yunhu_user_post":
            post_data = segment["data"]
            print(f"Post message received: {post_data.get('post_title', '')}")
        
        elif seg_type == "yunhu_user_sticker":
            sticker_url = segment["data"]["file_id"]
            print(f"Sticker message received: {sticker_url}")
        
        elif seg_type == "yunhu_user_button":
            buttons = segment["data"]["buttons"]
            print(f"Message contains buttons: {buttons}")
        
        elif seg_type == "a2ui":
            a2ui_data = segment["data"]["a2ui"]
            print(f"A2UI message received: {a2ui_data}")
    
    # Auto-reply with event.reply()
    await event.reply(f"Echo: {alt_message}")

@notice.on_notice()
async def handle_yunhu_user_notice(event):
    """Handle Yunhu user notice events"""
    if event.get("platform") != "yunhu_user":
        return
    
    detail_type = event.get("detail_type", "")
    
    if detail_type == "message_edit":
        message_id = event.get("message_id", "")
        user_nickname = event.get("user_nickname", "")
        edit_time = event.get("edit_time", 0)
        print(f"User {user_nickname} edited message {message_id}")
    
    elif detail_type == "yunhu_user_file_send":
        file_data = event.get("yunhu_user_file_send", {})
        print(f"Super file share received: {file_data}")
    
    elif detail_type == "yunhu_user_bot_board":
        board_data = event.get("yunhu_user_bot_board", {})
        bot_name = event.get("bot_name", "")
        print(f"Bot {bot_name} published a board: {board_data.get('content', '')}")
```

## Extension Field Notes

- All platform-specific fields are marked with the `yunhu_user_` prefix to avoid conflicts with standard fields
- Raw data is kept in the `yunhu_user_raw` field for access to the platform's complete original data
- The original event type is recorded in the `yunhu_user_raw_type` field (e.g. `push_message`, `edit_message`, etc.)
- `self.user_id` is the currently logged-in user ID (obtained from the login response)
- Super file share data is provided via the `yunhu_user_file_send` field
- Bot board data is provided via the `yunhu_user_bot_board` field

### Platform-specific message segment types

#### Form segment (yunhu_user_form)

When content_type is 5, the segment type is `yunhu_user_form`:

```json
{
    "type": "yunhu_user_form",
    "data": {
        "form": "form data"
    }
}
```

#### Post segment (yunhu_user_post)

When content_type is 6, the segment type is `yunhu_user_post`:

```json
{
    "type": "yunhu_user_post",
    "data": {
        "post_id": "post ID",
        "post_title": "post title",
        "post_content": "post content"
    }
}
```

| Field | Type | Description |
|------|------|------|
| `post_id` | string | Unique post identifier |
| `post_title` | string | Post title |
| `post_content` | string | Post content |

#### Sticker segment (yunhu_user_sticker)

When content_type is 7, the segment type is `yunhu_user_sticker`:

```json
{
    "type": "yunhu_user_sticker",
    "data": {
        "file_id": "sticker image URL"
    }
}
```

| Field | Type | Description |
|------|------|------|
| `file_id` | string | Sticker image URL |

#### Button segment (yunhu_user_button)

When a message contains buttons, a `yunhu_user_button` segment is attached:

```json
{
    "type": "yunhu_user_button",
    "data": {
        "buttons": [[{"text": "button text", "actionType": 3, "value": "value"}]]
    }
}
```

#### A2UI segment (a2ui)

When content_type is 14, the segment type is `a2ui`:

```json
{
    "type": "a2ui",
    "data": {
        "a2ui": "A2UI JSON data"
    }
}
```

---

## Multi-Account Configuration

### Configuration notes

YunhuUserAdapter supports configuring and running multiple user accounts simultaneously.

```toml
# config.toml
[YunhuUserAdapter]
ws_reconnect_interval = 30  # WebSocket reconnect interval (seconds)
ws_timeout = 70             # WebSocket timeout (seconds)

[YunhuUserAdapter.accounts.default]
email = "user1@example.com"  # User email (required)
password = "password1"       # User password (required)
platform = "windows"         # Login platform (optional, default windows)
device_id = ""               # Device ID (optional, auto-generated when empty)
poll_friend_requests = true  # Poll friend requests (optional, default true)
poll_interval = 60           # Friend request polling interval (seconds, optional, default 60)
enabled = true               # Whether enabled (optional, default true)

[YunhuUserAdapter.accounts.account2]
email = "user2@example.com"
password = "password2"
platform = "android"
device_id = "fixed_device_id_2"
enabled = true
```

**Configuration fields:**
- `email`: user email (required), used to log in to the Yunhu platform
- `password`: user password (required)
- `platform`: login platform identifier (optional, default `windows`); allowed values: `windows`, `macos`, `linux`, `ios`, `android`
- `device_id`: device ID (optional, auto-generated when empty); a fixed value is recommended for session consistency
- `poll_friend_requests`: whether to poll friend requests (optional, default `true`; see "Friend Request Handling")
- `poll_interval`: friend request polling interval (seconds, optional, default 60, minimum 5)
- `enabled`: whether this account is enabled (optional, default `true`)

**Adapter-level configuration:**
- `ws_reconnect_interval`: WebSocket reconnect interval (seconds, default 30)
- `ws_timeout`: WebSocket timeout (seconds, default 70)

**Important notes:**
1. The adapter obtains a token via email login, then receives events over WebSocket
2. After a WebSocket disconnect, it reconnects automatically, retrying up to 3 times
3. A fixed `device_id` per account is recommended for session consistency
4. Unmodified template accounts (default email and password) are skipped automatically

### Specifying the account with the Send DSL

Use the `Using()` method to choose which account sends the message. It accepts two kinds of arguments:
- **Account name**: the account name in the configuration (e.g. `default`, `account2`)
- **user_id**: the user ID obtained after login

```python
from ErisPulse.Core import adapter
yunhu_user = adapter.get("yunhu_user")

# Send using an account name
await yunhu_user.Send.Using("default").To("user", "user123").Text("Hello from account1!")

# Send using a user_id (automatically matched to the corresponding account)
await yunhu_user.Send.Using("user_id_here").To("group", "group456").Text("Hello from user!")

# Without specification, the first enabled account is used
await yunhu_user.Send.To("user", "user123").Text("Hello from default account!")
```

> **Tip:** when using a `user_id`, the system automatically finds the matching account in the configuration. This is especially useful for event replies: use `event["self"]["user_id"]` directly to reply via the same account.

### Account identity in events

Received events automatically include the corresponding user ID info:

```python
from ErisPulse.Core.Event import message

@message.on_message()
async def handle_message(event):
    if event["platform"] == "yunhu_user":
        # Get the currently logged-in user ID
        my_user_id = event["self"]["user_id"]
        print(f"Message from account: {my_user_id}")
        
        # Reply via the same account
        yunhu_user = adapter.get("yunhu_user")
        await yunhu_user.Send.Using(my_user_id).To(
            event["detail_type"],
            event["user_id"] if event["detail_type"] == "private" else event["group_id"]
        ).Text("Reply message")
```

### Log information

The adapter automatically includes account info in logs for debugging and tracing:

```
[INFO] Account default (user1@example.com) logged in, user ID: 12345678
[INFO] Account default WebSocket listener task started
[INFO] Account account2 (user2@example.com) logged in, user ID: 87654321
```

### Management interfaces

```python
# Get all account info
accounts = yunhu_user.accounts
# Return format: {"default": {"name": "default", "email": "...", "token": "...", "user_id": "...", ...}, ...}

# Check whether accounts are enabled
for account_name, account_config in yunhu_user._account_configs.items():
    print(f"{account_name}: enabled={account_config.enabled}")

# Get the HTTP client by account name
http_client = yunhu_user._get_http_client("default")

# Find an account by user_id
account_name = yunhu_user._get_account_by_user_id("12345678")
```

## API Calls

The adapter provides a `call_api` method for direct platform API calls:

```python
# Send a message
result = await yunhu_user.call_api("/send", 
    target_type="group", 
    target_id="group_id",
    account_id="default",
    message={"text": "Hello", "msg_type": 1}
)

# Edit a message
result = await yunhu_user.call_api("/edit",
    target_type="group",
    target_id="group_id",
    msg_id="msg_id",
    text="New content",
    content_type="text"
)

# Recall a message
result = await yunhu_user.call_api("/recall",
    target_type="group",
    target_id="group_id",
    msg_id="msg_id"
)

# Batch recall messages
result = await yunhu_user.call_api("/recall_batch",
    target_type="group",
    target_id="group_id",
    msg_id_list=["msg_id_1", "msg_id_2"]
)

# Get the message list
result = await yunhu_user.call_api("/list",
    chat_id="group_id",
    chat_type=2,
    msg_count=10,
    msg_id=""
)

# Get message edit records
result = await yunhu_user.call_api("/list_edit_record",
    msg_id="msg_id",
    size=10,
    page=1
)

# Button event report
result = await yunhu_user.call_api("/button_report",
    chat_id="group_id",
    chat_type=2,
    msg_id="msg_id",
    user_id="user_id",
    button_value="button_value"
)
```

**Supported API endpoints:**

| Endpoint | Description |
|------|------|
| `/send` | Send a message |
| `/edit` | Edit a message |
| `/recall` | Recall a message |
| `/recall_batch` | Batch recall messages |
| `/list` | Get the message list |
| `/list_by_seq` | Get messages by sequence |
| `/list_by_mid_seq` | Get messages by message ID and sequence |
| `/list_edit_record` | Get message edit records |
| `/button_report` | Button event report |