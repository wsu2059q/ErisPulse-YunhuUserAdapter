[English](platform-features.en.md) | [简体中文](platform-features.md) | [繁體中文](platform-features.zh-TW.md) | [日本語](platform-features.ja.md) | [Русский](platform-features.ru.md)

# 云湖ユーザープラットフォーム機能ドキュメント

YunhuUserAdapter は云湖ユーザーアカウントプロトコルに基づくアダプターで、ユーザーメールアカウントでログインし、WebSocket でイベントを受信し、統一されたイベント処理とメッセージ操作インターフェースを提供する。

---

## ドキュメント情報

- 対応モジュールバージョン: 4.7.0
- メンテナー: wsu2059
- 最終更新: 2026-12-13

## 基本情報

- プラットフォーム概要：云湖（Yunhu）はエンタープライズ級インスタントメッセージングプラットフォーム。本アダプターは**ユーザーアカウント**（ボットアカウントではなく）でやり取りする
- アダプター名：YunhuUserAdapter
- マルチアカウント対応：アカウント名で識別して複数のユーザーアカウントを設定可能
- チェーン修飾対応：`.Reply()` などのチェーン修飾メソッドに対応
- OneBot12 互換：OneBot12 形式メッセージの送信に対応
- 通信方式：メールログインで token を取得、WebSocket でイベント受信、HTTP + Protobuf でメッセージ送信
- セッションタイプ：プライベートチャット（user）、グループチャット（group）、ボットセッション（chat_type=3、4.6.1 以降 `private` にマッピング）

## v5 パラダイム更新（4.2.0）

- **BaseConverter 継承**；**spawn_background タスク帰属**（WS リッスンタスク）
- **ユーザー API 全集**（yhchatAPI full.proto / v1 エンドポイント基盤、protobuf over HTTP）：
  - ユーザー：get_user / edit_nickname / edit_avatar
  - フレンド：アドレス帳 / 申請リスト / 申請 / 承認 / 無視 / 削除
  - グループ：グループ情報 / メンバーリスト / 作成 / 解散 / 招待 / 退出 / ミュート / ボットリスト
  - セッション：セッションリスト；メッセージ：リスト / 撤回 / ボタン報告
- **フレームワークソフト依存**：実行時に ErisPulse>=2.7.1 を検出して通知。起動時にバージョンログを出力

## v4.7.0 プロトコルと契約のアップグレード

- **リクエストボディを yhchatAPI ドキュメントに整合**：`friend/apply` → `{chatId, chatType, remark}`；`agree-apply`/`ignore-apply` → `{id, agree/ignore}`；`delete-friend` → `{chatId, chatType}`；`group/invite` はメンバー毎に `{chatId, chatType, groupId}`；`gag-member` → `gag`
- **フレンド申請 request_id**：合成イベントはプラットフォーム申請 ID を使用（申請者 user_id 解決はフォールバック）。`Request.accept/reject` がエンドツーエンドで動作
- **WS ログインプラットフォーム**：値を正規化（`mac`→`macos`、`web`→`Web`、`fuchsia` を追加）
- **WS イベント拡張**：`blocked_message`、`bot_board_message_dismiss`、`invite_apply`、`live_*`、`risk_warning`、`group_live_invite_add`、汎用シグナリング
- **メッセージフィールド**：受信 @（Content `at`）、`post_image_url`、`video_duration`、`live_*`；送信レスポンスに `sequence` / `live_join_token`
- **標準アクション**：`get_user_info`、`get_friend_list`、`get_group_list`、`get_group_member_info`、`set_group_name`、`upload_file`、`get_file` を追加。`get_group_info` / `get_group_member_list` は正規化 data を返す
- **エンドポイント拡張**：メッセージ削除/転送/A2UI 送信/画像一覧/ダウンロード記録、グループタグ一式、グループメッセージ種別制限/グループ編集/ボット削除/招待承認/コマンド一覧/ボイスルーム、会話既読/並び替え/削除、フレンド通知オフ/申請削除、オンラインデバイス/デバイスオフライン/ログアウト/プロフィール/フレンドメモ/異議申し立て

## 接続済みプラットフォーム機能一覧

### イベント受信（WebSocket、protobuf エンコード）

| WS cmd | イベント | 説明 |
|--------|------|------|
| `push_message` | `message` | プライベート/グループ/Bot セッションメッセージ（テキスト/HTML/Markdown/画像/動画/音声/ファイル/スタンプ/フォーム/記事/ステッカー/ボタン/A2UI） |
| `edit_message` | `notice` (`message_edit`) | メッセージ編集通知 |
| `file_send_message` | `notice` (`yunhu_user_file_send`) | スーパーファイル共有 |
| `bot_board_message` | `notice` (`yunhu_user_bot_board`) | ボット掲示板（action=set） |
| `bot_board_message_dismiss` | `notice` (`yunhu_user_bot_board`) | ボット掲示板の解除（action=dismiss） |
| `blocked_message` | `notice` (`yunhu_user_blocked_message`) | ブロック/封禁メッセージ |
| `invite_apply` | `notice` (`yunhu_user_invite_apply`) | 招待あり（状態のみ） |
| `live_*` | `notice` (`yunhu_user_live`) | 音声/ビデオ通話イベント |
| `risk_warning` | `notice` (`yunhu_user_risk_warning`) | リスク警告 |
| `group_live_invite_add` | `notice` (`yunhu_user_live_invite`) | グループ音声招待 |
| `new`/`bye`/`offer`/`answer`/`candidate`/`leave`/`keepalive` | `notice` (`yunhu_user_signal`) | 汎用シグナリング |

### Api DSL メソッド対照（YunhuHTTPClient → ユーザー API v1 エンドポイント）

| 分類 | Api メソッド | エンドポイント | 説明 |
|------|---------|------|------|
| アカウント | `get_self_info()` | `/user/info` | ログインユーザー情報（ニックネーム/アバター/user_id） |
| ユーザー | `get_user(user_id)` | `/user/get-user` | ユーザー詳細情報 |
| ユーザー | `edit_nickname(nickname)` | `/user/edit-nickname` | 自分のニックネームを変更 |
| ユーザー | `edit_avatar(url)` | `/user/edit-avatar` | 自分のアバターを変更 |
| フレンド | `get_friend_address_book(md5)` | `/friend/address-book-list` | アドレス帳（カーソルページング） |
| フレンド | `get_friend_requests()` | `/friend/request-list` | フレンド/グループ参加申請リスト |
| フレンド | `friend_apply(user_id, desc, chat_type=1)` | `/friend/apply` | 追加申請（chatId/chatType/remark） |
| フレンド | `friend_agree_apply(id)` / `friend_handle_apply(id, agree)` | `/friend/agree-apply` | プラットフォーム申請 ID で処理 |
| フレンド | `friend_ignore_apply(id)` / `friend_ignore_apply_by_id(id)` | `/friend/ignore-apply` | 申請を無視 |
| フレンド | `friend_delete(user_id, chat_type=1)` | `/friend/delete-friend` | フレンド/グループ/ボットを削除 |
| グループ | `get_group_info(group_id)` | `/group/info` | グループ情報 |
| グループ | `get_group_member_list(group_id)` | `/group/list-member` | グループメンバーリスト（キーワード対応） |
| グループ | `create_group(name, ...)` | `/group/create-group` | グループを作成 |
| グループ | `dismiss_group(group_id)` | `/group/dismiss-group` | グループを解散 |
| グループ | `group_invite(group_id, user_ids, chat_type=1)` | `/group/invite` | メンバー毎に招待 |
| グループ | `group_remove_member(group_id, user_id)` | `/group/remove-member` | グループメンバーを退出させる |
| グループ | `group_gag_member(group_id, user_id, 秒)` | `/group/gag-member` | グループメンバーをミュート（フィールド `gag`、0=解除） |
| グループ | `get_group_bot_list(group_id)` | `/group/bot-list` | グループ内ボットリスト |
| セッション | `get_conversation_list(md5)` | `/conversation/list` | セッションリスト（カーソルページング） |
| メッセージ | `get_message_list(chat_id, chat_type, ...)` | `/msg/list-message` | メッセージリスト（複数のページング変種は HTTP クライアント参照） |
| メッセージ | `delete_message(msg_id, chat_id, chat_type)` | `/msg/recall-msg` | メッセージ撤回（一括撤回は HTTP クライアント参照） |
| メッセージ | `button_report(...)` | `/msg/button-report` | ボタンクリック報告 |
| メタアクション | `get_status` / `get_version` / `get_supported_actions` | - | 実行状態/バージョン/対応アクション |

### 未接続（エンドポイント既知、full.proto メッセージ完備、必要に応じて拡張可能）

- ユーザー：検証コードログイン、勲章、金豆記録、携帯/メール紐付け、通知設定、ユーザーデータ保存・取得
- フレンド：通知オフ（no-notify）、申請記録削除
- グループ：コマンドリスト、カテゴリ、推薦、ライブ配信ルーム、グループ情報/グループニックネーム/キーワード編集、参加自動承認、グループファイル制限、イベント SSE
- セッション：ピン留め/並べ替え/削除、通知オフ
- メッセージ：転送、A2UI 提出、メッセージリスト画像取得、ファイルダウンロード記録
- グループタグ：list / relate / relate-cancel / create / edit / delete / members（エンドポイント `/group-tag/*`）

> 拡張方法：`YunhuHTTPClient` に既存パターンでメソッドを追加（`_proto_request` / `_json_request` 汎用ラッパー）、次に `Api` クラスで公開する。エンドポイントとメッセージ定義は `yhchatAPI/src/api/v1/*.md` と `yhchatAPI/src/full.proto` を参照。

### ユーザー API 例

```python
from ErisPulse import sdk
yunhu_user = sdk.adapter.get("yunhu_user")

result = await yunhu_user.Api.get_self_info()
result = await yunhu_user.Api.get_friend_requests()          # フレンド申請リスト
await yunhu_user.Api.friend_agree_apply(user_id)             # フレンド申請を承認
result = await yunhu_user.Api.get_group_member_list(group_id)
result = await yunhu_user.Api.get_conversation_list()        # セッションリスト
await yunhu_user.Api.delete_message(msg_id, chat_id, chat_type)  # 撤回
```

## フレンド申請処理（4.6.0 新機能）

云湖ユーザー側 WebSocket は**フレンド申請イベントをプッシュしない**。アダプターはデフォルトで申請リストのポーリングを有効にし、標準リクエストイベントを合成する（リクエスト操作仕様に準拠）：

- **アカウント設定**：`poll_friend_requests = true`（デフォルトオン）、`poll_interval = 60`（ポーリング間隔秒、最小 5 秒）。`false` でポーリングをオフにできる
- **ポーリングロジック**：間隔ごとに `/friend/request-list` を取得し、**新規申請**を diff で抽出して標準 request イベントを合成：
  - `type="request"`、`detail_type="friend"`
  - `request_id` = **プラットフォーム申請 ID**（申請者 user_id 解決はフォールバック）
  - `user_nickname` / `comment` は申請プロフィール由来。元エントリは `yunhu_user_raw` に保持
- **イベント重複排除**：処理済みの申請は重複イベントを生成しない

### モジュール側承認（イベント方式）

```python
from ErisPulse.Core.Event import request

@request.on_friend_request()
async def handle_friend_request(event):
    if event.get("platform") != "yunhu_user":
        return

    applicant = event.get("user_id")
    nickname = event.get("user_nickname", "")
    comment = event.get("comment", "")
    print(f"フレンド申請: {nickname}({applicant}) コメント: {comment}")

    # フレンド申請を承認（accept = フレンド承認）
    await event.approve()
    # または申請を無視（reject = 無視）
    # await event.reject()
```

### アダプター直接呼び出し（Request DSL）

```python
from ErisPulse.Core import adapter
yunhu_user = adapter.get("yunhu_user")

# request_id は申請側 user_id
await yunhu_user.Request("申請者user_id").accept()   # accept = フレンド承認
await yunhu_user.Request("申請者user_id").reject()   # reject = 申請を無視

# マルチアカウント：アカウントを指定して承認
await yunhu_user.Request("申請者user_id").Using("default").accept()
```

> `accept()` は内部で `/friend/agree-apply` を呼び出し、`reject()` は `/friend/ignore-apply` を呼び出す。どちらも標準レスポンスを返す（`status` / `retcode` / `message` / `yunhu_user_raw`）。

## 標準化アラインメント（4.6.1）

レスポンス構造とエラーコードは API レスポンス仕様に準拠する。

### 標準レスポンス

Api DSL の 20 メソッドは一律標準レスポンスを返す：`status` / `retcode` / `data` / `message_id` / `message`。プラットフォーム生データは `data` とトップレベル `yunhu_user_raw` の両方に存在。`get_self_info` の生データはレスポンスのトップレベル `yunhu_user_raw` に移動した。

### エラーコード仕様

| retcode | 意味 | 説明 |
|---------|------|------|
| 0 | 成功 | — |
| 33001 | ネットワークエラー | HTTP/WS 接続系の異常 |
| 34100 | プラットフォーム失敗 | 云湖ユーザー側が失敗を返した。元のレスポンスは `yunhu_user_raw` に保持 |
| 10002 | 非対応 | プラットフォームに対応能力がない標準アクション |
| 10003 | パラメーターエラー | request_id 欠落、利用可能アカウントなしなど |

### イベントフィールド修正

- **`chat_type=3`（ボットセッション）は `private` にマッピング**（旧 `"bot"` は非標準受信タイプ。元の chat_type は `yunhu_user_raw` に保持）
- **`edit_message` イベント id に `edit:` プレフィックスを付与**：create イベントと同じ id になって下流の重複排除にのみ込まれることがなくなった
- **`message_id` は常に存在**：欠落時は空文字フォールバック
- **イベント `time` はメッセージ自身のタイムスタンプを使用**（秒単位）。アダプター処理時刻の一律採用は廃止

### アカウントとマルチアカウント

- `call_api` はアカウントフィールドの二重互換に対応：`account_id`（標準名）/ `_account_id`（旧名）。フレームワーク ApiDSL（`Api.Using(...)`）が自動適応
- `Send` は `send_context` を読み取る（イベントアカウントのフォールバック）：イベントコンテキストから `Send` を呼び出すとデフォルトで送信元アカウントにフォールバック
- イベント返信は `event.reply()` の直接使用を推奨。受理アカウントに自動ルーティングされる

---

## 対応する送信メッセージタイプ

すべての送信メソッドはチェーン構文で実装。例：
```python
from ErisPulse.Core import adapter
yunhu_user = adapter.get("yunhu_user")

await yunhu_user.Send.To("user", user_id).Text("Hello World!")
```

対応する送信タイプ：
- `.Text(text: str, buttons: Optional[List] = None)`：プレーンテキストメッセージを送信。
- `.Html(html: str, buttons: Optional[List] = None)`：HTML 形式メッセージを送信。
- `.Markdown(markdown: str, buttons: Optional[List] = None)`：Markdown 形式メッセージを送信。
- `.MergeForward(nodes, title="合并聊天记录")`：まとめ転送メッセージを送信（デフォルトタイトルはリテラル「合并聊天记录」（まとめチャット履歴）。`<details>` 折りたたみ HTML カードとしてレンダリングし、msg_type=8 の HTML チャネルで送信）。
- `.Image(file: Union[str, bytes], buttons: Optional[List] = None)`：画像メッセージを送信。URL、ローカルパス、バイナリデータに対応。
- `.Video(file: Union[str, bytes], buttons: Optional[List] = None)`：動画メッセージを送信。URL、ローカルパス、バイナリデータに対応。
- `.Audio(file: Union[str, bytes], buttons: Optional[List] = None)`：音声メッセージを送信。URL、ローカルパス、バイナリデータに対応。音声長を自動検出。
- `.Voice(file: Union[str, bytes], buttons: Optional[List] = None)`：`.Audio()` のエイリアス。
- `.File(file: Union[str, bytes], file_name: Optional[str] = None, buttons: Optional[List] = None)`：ファイルメッセージを送信。URL、ローカルパス、バイナリデータに対応。
- `.Face(file: Union[str, bytes], buttons: Optional[List] = None)`：スタンプ/ステッカーメッセージを送信。ステッカーID、ステッカーURL、バイナリ画像データに対応。
- `.A2ui(a2ui_data: Union[str, Dict, List], buttons: Optional[List] = None)`：A2UI メッセージを送信（メッセージタイプ 14）。A2UI JSON データは text フィールドに入れて送信。
- `.Edit(msg_id: str, text: str, content_type: str = "text")`：既存メッセージを編集。
- `.Recall(msg_id: str)`：メッセージを撤回。
- `.Raw_ob12(message: Union[List, Dict])`：OneBot12 形式メッセージを送信。

### メディアファイル処理

すべてのメディアタイプ（画像、動画、音声、ファイル）は以下の入力方式に対応：
- **URL**：`"https://example.com/image.jpg"` — 自動ダウンロード後にアップロード
- **ローカルパス**：`"/path/to/file.jpg"` — 自動読み込み後にアップロード
- **バイナリデータ**：`open("file.jpg", "rb").read()` — 直接アップロード

メディアファイルは七牛クラウドストレージに自動アップロードされ、以下の特性に対応：
- `filetype` ライブラリでファイルタイプと MIME を自動検出
- ファイルサイズを自動計算
- 音声ファイルの長さを自動検出（MP3、MP4/M4A 形式対応）

### ボタンパラメーターの説明

`buttons` パラメーターはネストされたリストで、ボタンのレイアウトと機能を表す。各ボタンオブジェクトは以下のフィールドを含む：

| フィールド | 型 | 必須 | 説明 |
|--------------|--------|----------|----------------------------------------------------------------------|
| `text` | string | はい | ボタン上の文字 |
| `actionType` | int | はい | アクションタイプ：<br>`1`: URL ジャンプ<br>`2`: コピー<br>`3`: クリック報告 |
| `url` | string | いいえ | `actionType=1` 時に使用。ジャンプ先 URL |
| `value` | string | いいえ | `actionType=2` 時、この値がクリップボードにコピーされる<br>`actionType=3` 時、この値がサブスクライバーに送信される |

例：
```python
buttons = [
    [
        {"text": "コピー", "actionType": 2, "value": "xxxx"},
        {"text": "クリックでジャンプ", "actionType": 1, "url": "http://www.baidu.com"},
        {"text": "イベント報告", "actionType": 3, "value": "xxxxx"}
    ]
]
await yunhu_user.Send.To("user", user_id).Buttons(buttons).Text("ボタン付きメッセージ")
```

### チェーン修飾メソッド（組み合わせ可能）

チェーン修飾メソッドは `self` を返し、チェーン呼び出しに対応。最終送信メソッドの前に呼び出すこと：

- `.Reply(message_id: str)`：指定メッセージに返信。
- `.At(user_id: str)`：指定ユーザーを@（テキスト形式 @user_id）。
- `.AtAll()`：全員を@（疑似@全体。@all テキストを送信）。
- `.Buttons(buttons: List)`：ボタンを追加。

> **注意：** ユーザーアカウントは特殊で、管理者でなくても@全体が可能だが、ここの `AtAll()` は「@全体」テキストを送るだけの疑似@全体である。

### チェーン呼び出し例

```python
# 基本送信
await yunhu_user.Send.To("user", user_id).Text("Hello")

# メッセージに返信
await yunhu_user.Send.To("group", group_id).Reply(msg_id).Text("返信メッセージ")

# 返信 + ボタン
await yunhu_user.Send.To("group", group_id).Reply(msg_id).Buttons(buttons).Text("返信とボタン付きメッセージ")

# アカウント指定 + 返信 + ボタン
await yunhu_user.Send.Using("default").To("group", group_id).Reply(msg_id).Buttons(buttons).Text("完全なチェーン呼び出し")
```

### OneBot12 メッセージ対応

アダプターは OneBot12 形式メッセージの送信に対応し、クロスプラットフォームのメッセージ互換を容易にする：

- `.Raw_ob12(message: List[Dict], **kwargs)`：OneBot12 形式メッセージを送信。

```python
# OneBot12 形式メッセージを送信
ob12_msg = [{"type": "text", "data": {"text": "Hello"}}]
await yunhu_user.Send.To("user", user_id).Raw_ob12(ob12_msg)

# チェーン修飾と併用
ob12_msg = [{"type": "text", "data": {"text": "返信メッセージ"}}]
await yunhu_user.Send.To("group", group_id).Reply(msg_id).Raw_ob12(ob12_msg)
```

Raw_ob12 は混合メッセージセグメントの自動グループ処理に対応：
- `text`、`mention` タイプは 1 グループにまとめて送信可能
- `image`、`video`、`audio`、`file`、`face`、`markdown`、`html`、`a2ui` などは各自独立グループ
- `reply` タイプは任意のグループに付加可能

## 送信メソッドの戻り値

すべての送信メソッドは Task オブジェクトを返し、直接 await で送信結果を取得できる。戻り値は ErisPulse アダプター標準化戻り値仕様に準拠：

```python
{
    "status": "ok",           // 実行状態
    "retcode": 0,             // リターンコード
    "data": {...},            // レスポンスデータ
    "message_id": "123456",   // メッセージID
    "message": "",            // エラー情報
    "yunhu_user_raw": {...}   // 元のレスポンスデータ
}
```

## 固有イベントタイプ

本平台の機能を使う前に `platform == "yunhu_user"` の検出が必要。

### 核心的差異点

1. 固有イベントタイプ：
    - スーパーファイル共有：`yunhu_user_file_send`
    - ボット掲示板：`yunhu_user_bot_board`
    - メッセージ編集通知：`message_edit`
    - メッセージ削除通知：`message_delete`（撤回）
2. 固有メッセージセグメントタイプ：
    - フォームセグメント：`yunhu_user_form`
    - 記事セグメント：`yunhu_user_post`
    - ステッカーセグメント：`yunhu_user_sticker`
    - ボタンセグメント：`yunhu_user_button`
    - A2UI セグメント：`a2ui`
3. 拡張フィールド：
    - すべての固有フィールドは `yunhu_user_` プレフィックスで識別
    - 生データは `yunhu_user_raw` フィールドに保持
    - 元のイベントタイプは `yunhu_user_raw_type` フィールドに記録
    - プライベートチャットでは `self.user_id` が現在ログイン中のユーザーID

### 対応する元イベントタイプ

| 元イベントタイプ | OneBot12 タイプ | 説明 |
|-------------|--------------|------|
| `push_message` | `message` | プッシュメッセージ（プライベート、グループ、Bot セッション） |
| `edit_message` | `notice` (`message_edit`) | メッセージ編集イベント |
| `file_send_message` | `notice` (`yunhu_user_file_send`) | スーパーファイル共有イベント |
| `bot_board_message` | `notice` (`yunhu_user_bot_board`) | ボット掲示板イベント |

> その他のイベントタイプ（`heartbeat_ack`、`draft_input`、`stream_message` など）は無視される。

### OneBot12 対応 detail_type

| OneBot12 detail_type | 云湖 chat_type | 説明 |
|---------------------|---------------|------|
| `private` | 1 | プライベートメッセージ |
| `group` | 2 | グループメッセージ |
| `private` | 3 | ボットセッション（4.6.1 以降 `private` にマッピング。旧 `"bot"` は非標準。元の chat_type は `yunhu_user_raw` に保持） |

### メッセージイベント例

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
        {"type": "text", "data": {"text": "メッセージ内容"}}
    ],
    "alt_message": "メッセージ内容",
    "user_id": "sender_user_id",
    "user_nickname": "送信者ニックネーム",
    "group_id": "group_id",
    "message_id": "msg_id",
    "yunhu_user_raw": {...},
    "yunhu_user_raw_type": "push_message"
}
```

### メッセージ編集通知例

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
    "user_nickname": "送信者ニックネーム",
    "edit_time": 1234567890,
    "group_id": "group_id",
    "yunhu_user_raw": {...},
    "yunhu_user_raw_type": "edit_message"
}
```

### スーパーファイル共有イベント例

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
        "send_user_id": "送信者ID",
        "user_id": "受信ユーザーID",
        "send_type": "送信タイプ",
        "data": "ファイルデータ"
    },
    "yunhu_user_raw": {...},
    "yunhu_user_raw_type": "file_send_message"
}
```

### ボット掲示板イベント例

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
    "bot_name": "ボット名",
    "yunhu_user_bot_board": {
        "bot_id": "bot_id",
        "chat_id": "chat_id",
        "chat_type": 1,
        "content": "掲示板内容",
        "content_type": 1,
        "last_update_time": 1234567890
    },
    "yunhu_user_raw": {...},
    "yunhu_user_raw_type": "bot_board_message"
}
```

### イベント処理例

```python
from ErisPulse.Core.Event import message, notice

@message.on_message()
async def handle_yunhu_user_message(event):
    """云湖ユーザーメッセージを処理"""
    if event.get("platform") != "yunhu_user":
        return
    
    user_id = event.get("user_id", "")
    user_nickname = event.get("user_nickname", "")
    alt_message = event.get("alt_message", "")
    
    print(f"ユーザー {user_nickname}({user_id}): {alt_message}")
    
    # メッセージセグメント内の固有タイプを確認
    for segment in event.get("message", []):
        seg_type = segment.get("type", "")
        
        if seg_type == "yunhu_user_form":
            form_data = segment["data"]["form"]
            print(f"フォームメッセージ受信: {form_data}")
        
        elif seg_type == "yunhu_user_post":
            post_data = segment["data"]
            print(f"記事メッセージ受信: {post_data.get('post_title', '')}")
        
        elif seg_type == "yunhu_user_sticker":
            sticker_url = segment["data"]["file_id"]
            print(f"ステッカーメッセージ受信: {sticker_url}")
        
        elif seg_type == "yunhu_user_button":
            buttons = segment["data"]["buttons"]
            print(f"メッセージにボタンを含む: {buttons}")
        
        elif seg_type == "a2ui":
            a2ui_data = segment["data"]["a2ui"]
            print(f"A2UI メッセージ受信: {a2ui_data}")
    
    # event.reply() で自動返信
    await event.reply(f"Echo: {alt_message}")

@notice.on_notice()
async def handle_yunhu_user_notice(event):
    """云湖ユーザー通知イベントを処理"""
    if event.get("platform") != "yunhu_user":
        return
    
    detail_type = event.get("detail_type", "")
    
    if detail_type == "message_edit":
        message_id = event.get("message_id", "")
        user_nickname = event.get("user_nickname", "")
        edit_time = event.get("edit_time", 0)
        print(f"ユーザー {user_nickname} がメッセージ {message_id} を編集")
    
    elif detail_type == "yunhu_user_file_send":
        file_data = event.get("yunhu_user_file_send", {})
        print(f"スーパーファイル共有受信: {file_data}")
    
    elif detail_type == "yunhu_user_bot_board":
        board_data = event.get("yunhu_user_bot_board", {})
        bot_name = event.get("bot_name", "")
        print(f"ボット {bot_name} が掲示板を公開: {board_data.get('content', '')}")
```

## 拡張フィールドの説明

- すべての固有フィールドは `yunhu_user_` プレフィックスで識別し、標準フィールドとの衝突を回避
- 生データは `yunhu_user_raw` フィールドに保持し、云湖プラットフォームの完全な元データにアクセス可能
- 元のイベントタイプは `yunhu_user_raw_type` フィールドに記録（`push_message`、`edit_message` など）
- `self.user_id` は現在ログイン中のユーザーID（ログインレスポンスから取得）
- スーパーファイル共有は `yunhu_user_file_send` フィールドでファイル共有データを提供
- ボット掲示板は `yunhu_user_bot_board` フィールドで掲示板データを提供

### 固有メッセージセグメントタイプ

#### フォームセグメント (yunhu_user_form)

content_type が 5 のとき、セグメントタイプは `yunhu_user_form`：

```json
{
    "type": "yunhu_user_form",
    "data": {
        "form": "フォームデータ"
    }
}
```

#### 記事セグメント (yunhu_user_post)

content_type が 6 のとき、セグメントタイプは `yunhu_user_post`：

```json
{
    "type": "yunhu_user_post",
    "data": {
        "post_id": "記事ID",
        "post_title": "記事タイトル",
        "post_content": "記事内容"
    }
}
```

| フィールド | 型 | 説明 |
|------|------|------|
| `post_id` | string | 記事一意識別子 |
| `post_title` | string | 記事タイトル |
| `post_content` | string | 記事内容 |

#### ステッカーセグメント (yunhu_user_sticker)

content_type が 7 のとき、セグメントタイプは `yunhu_user_sticker`：

```json
{
    "type": "yunhu_user_sticker",
    "data": {
        "file_id": "ステッカー画像URL"
    }
}
```

| フィールド | 型 | 説明 |
|------|------|------|
| `file_id` | string | ステッカー画像URL |

#### ボタンセグメント (yunhu_user_button)

メッセージにボタンが含まれる場合、`yunhu_user_button` セグメントが付加される：

```json
{
    "type": "yunhu_user_button",
    "data": {
        "buttons": [[{"text": "ボタン文字", "actionType": 3, "value": "値"}]]
    }
}
```

#### A2UI セグメント (a2ui)

content_type が 14 のとき、セグメントタイプは `a2ui`：

```json
{
    "type": "a2ui",
    "data": {
        "a2ui": "A2UI JSONデータ"
    }
}
```

---

## マルチアカウント設定

### 設定説明

YunhuUserAdapter は複数のユーザーアカウントの同時設定・実行に対応。

```toml
# config.toml
[YunhuUserAdapter]
ws_reconnect_interval = 30  # WebSocket再接続間隔（秒）
ws_timeout = 70             # WebSocketタイムアウト（秒）

[YunhuUserAdapter.accounts.default]
email = "user1@example.com"  # ユーザーメール（必須）
password = "password1"       # ユーザーパスワード（必須）
platform = "windows"         # ログインプラットフォーム（任意、デフォルトwindows）
device_id = ""               # デバイスID（任意、空なら自動生成）
poll_friend_requests = true  # フレンド申請ポーリング（任意、デフォルトtrue）
poll_interval = 60           # フレンド申請ポーリング間隔（秒、任意、デフォルト60）
enabled = true               # 有効にするか（任意、デフォルトtrue）

[YunhuUserAdapter.accounts.account2]
email = "user2@example.com"
password = "password2"
platform = "android"
device_id = "fixed_device_id_2"
enabled = true
```

**設定項目の説明：**
- `email`：ユーザーメール（必須）。云湖プラットフォームへのログインに使用
- `password`：ユーザーパスワード（必須）
- `platform`：ログインプラットフォーム識別子（任意、デフォルト `windows`）。選択肢：`windows`、`macos`、`linux`、`ios`、`android`
- `device_id`：デバイスID（任意、空なら自動生成）。セッション一貫性のため固定値の入力を推奨
- `poll_friend_requests`：フレンド申請をポーリングするか（任意、デフォルト `true`。「フレンド申請処理」参照）
- `poll_interval`：フレンド申請ポーリング間隔（秒、任意、デフォルト 60、最小 5）
- `enabled`：このアカウントを有効にするか（任意、デフォルト `true`）

**アダプターレベル設定：**
- `ws_reconnect_interval`：WebSocket 再接続間隔（秒、デフォルト 30）
- `ws_timeout`：WebSocket タイムアウト（秒、デフォルト 70）

**重要な注意：**
1. アダプターはメールログイン方式で token を取得し、ログイン後は WebSocket でイベントを受信
2. WebSocket 切断後は自動再接続し、最大 3 回リトライ
3. セッション一貫性のため、アカウントごとに固定 `device_id` の設定を推奨
4. 未変更のテンプレートアカウント（デフォルトメールとパスワード）は自動スキップ

### Send DSL でアカウントを指定

`Using()` メソッドでどのアカウントで送信するか指定できる。2 種類のパラメーターに対応：
- **アカウント名**：設定内のアカウント名（例：`default`、`account2`）
- **user_id**：ログイン後に取得したユーザー ID

```python
from ErisPulse.Core import adapter
yunhu_user = adapter.get("yunhu_user")

# アカウント名を指定して送信
await yunhu_user.Send.Using("default").To("user", "user123").Text("Hello from account1!")

# user_id を指定して送信（対応アカウントに自動マッチ）
await yunhu_user.Send.Using("user_id_here").To("group", "group456").Text("Hello from user!")

# 未指定時は最初に有効なアカウントを使用
await yunhu_user.Send.To("user", "user123").Text("Hello from default account!")
```

> **ヒント：** `user_id` 使用時、システムは設定内の一致アカウントを自動検索する。イベント返信時に特に便利で、`event["self"]["user_id"]` をそのまま使って同一アカウントで返信できる。

### イベント内のアカウント識別

受信イベントには対応するユーザーID情報が自動付与される：

```python
from ErisPulse.Core.Event import message

@message.on_message()
async def handle_message(event):
    if event["platform"] == "yunhu_user":
        # 現在ログイン中のユーザーIDを取得
        my_user_id = event["self"]["user_id"]
        print(f"メッセージ送信元アカウント: {my_user_id}")
        
        # 同一アカウントで返信
        yunhu_user = adapter.get("yunhu_user")
        await yunhu_user.Send.Using(my_user_id).To(
            event["detail_type"],
            event["user_id"] if event["detail_type"] == "private" else event["group_id"]
        ).Text("返信メッセージ")
```

### ログ情報

アダプターはログにアカウント情報を自動付与し、デバッグと追跡を容易にする：

```
[INFO] アカウント default (user1@example.com) ログイン成功、ユーザーID: 12345678
[INFO] アカウント default WebSocket リッスンタスク起動済み
[INFO] アカウント account2 (user2@example.com) ログイン成功、ユーザーID: 87654321
```

### 管理インターフェース

```python
# 全アカウント情報を取得
accounts = yunhu_user.accounts
# 戻り形式: {"default": {"name": "default", "email": "...", "token": "...", "user_id": "...", ...}, ...}

# アカウントが有効か確認
for account_name, account_config in yunhu_user._account_configs.items():
    print(f"{account_name}: enabled={account_config.enabled}")

# アカウント名で HTTP クライアントを取得
http_client = yunhu_user._get_http_client("default")

# user_id でアカウントを検索
account_name = yunhu_user._get_account_by_user_id("12345678")
```

## API 呼び出し

アダプターは `call_api` メソッドを提供し、プラットフォーム API の直接呼び出しに対応：

```python
# メッセージ送信
result = await yunhu_user.call_api("/send", 
    target_type="group", 
    target_id="group_id",
    account_id="default",
    message={"text": "Hello", "msg_type": 1}
)

# メッセージ編集
result = await yunhu_user.call_api("/edit",
    target_type="group",
    target_id="group_id",
    msg_id="msg_id",
    text="新しい内容",
    content_type="text"
)

# メッセージ撤回
result = await yunhu_user.call_api("/recall",
    target_type="group",
    target_id="group_id",
    msg_id="msg_id"
)

# メッセージ一括撤回
result = await yunhu_user.call_api("/recall_batch",
    target_type="group",
    target_id="group_id",
    msg_id_list=["msg_id_1", "msg_id_2"]
)

# メッセージリスト取得
result = await yunhu_user.call_api("/list",
    chat_id="group_id",
    chat_type=2,
    msg_count=10,
    msg_id=""
)

# メッセージ編集記録取得
result = await yunhu_user.call_api("/list_edit_record",
    msg_id="msg_id",
    size=10,
    page=1
)

# ボタンイベント報告
result = await yunhu_user.call_api("/button_report",
    chat_id="group_id",
    chat_type=2,
    msg_id="msg_id",
    user_id="user_id",
    button_value="button_value"
)
```

**対応 API エンドポイント：**

| エンドポイント | 説明 |
|------|------|
| `/send` | メッセージ送信 |
| `/edit` | メッセージ編集 |
| `/recall` | メッセージ撤回 |
| `/recall_batch` | メッセージ一括撤回 |
| `/list` | メッセージリスト取得 |
| `/list_by_seq` | シーケンスによるメッセージ取得 |
| `/list_by_mid_seq` | メッセージIDとシーケンスによるメッセージ取得 |
| `/list_edit_record` | メッセージ編集記録取得 |
| `/button_report` | ボタンイベント報告 |