[English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | [日本語](README.ja.md) | [Русский](README.ru.md)

<div align="center">

<img src=".github/assets/ErisPulseLogo.png" width="180" alt="ErisPulse YunhuUserAdapter" />

# ErisPulse YunhuUserAdapter

**Адаптер на пользовательских аккаунтах Yunhu — управляйте ботом через личный аккаунт.**

<p>
  <a href="./LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License"></a>
  <img src="https://raw.githubusercontent.com/ErisPulse/.github/main/assets/badges/adapter.svg" alt="ErisPulse">
</p>

</div>

---

Адаптер ErisPulse на протоколе пользовательских аккаунтов Yunhu: поддержка нескольких аккаунтов, постоянное WebSocket-соединение с автопереподключением, полный набор возможностей приёма/отправки сообщений — текст / изображения / видео / файлы / голос / Markdown / HTML / A2UI.

## Установка

```bash
pip install ErisPulse-YunhuUserAdapter
```

## Использование

### Базовое использование

```python
from ErisPulse.Core import adapter

# Получить экземпляр адаптера
yunhu = adapter.get("yunhu_user")

# Отправить текстовое сообщение
await yunhu.Send.To("user", "user_id").Text("Hello World!")

# Отправить в групповой чат
await yunhu.Send.To("group", "group_id").Text("Групповое сообщение")

# Отправить изображение
await yunhu.Send.To("group", "group_id").Image("https://example.com/image.jpg")
```

### Использование нескольких аккаунтов

```python
from ErisPulse.Core import adapter

yunhu = adapter.get("yunhu_user")

# Отправка через указанный аккаунт
await yunhu.Send.Using("default").To("group", "group_id").Text("Сообщение от аккаунта по умолчанию")

# Отправка через второй аккаунт
await yunhu.Send.Using("account2").To("user", "user_id").Text("Сообщение от аккаунта 2")

# Или метод Account (эквивалентен Using)
await yunhu.Send.Account("account2").To("group", "group_id").Text("Содержимое сообщения")
```

### Цепочные модификаторы

```python
# Ответ на сообщение
await yunhu.Send.To("group", "group_id").Reply("message_id").Text("Содержимое ответа")

await yunhu.Send.To("group", "group_id").Reply("message_id").At("user_id").Text("@пользователя и ответ")

# Поскольку пользовательские аккаунты особенные, @всех работает даже без прав администратора;
# здесь отправляется только текст «@всех» — псевдо-@всех
await yunhu.Send.To("group", "group_id").Reply("message_id").AtAll().Text("@всех и ответ")

# Добавить кнопки
buttons = [
    [
        {"text": "Подтвердить", "actionType": 3, "value": "confirm"},
        {"text": "Отмена", "actionType": 3, "value": "cancel"}
    ]
]
await yunhu.Send.To("group", "group_id").Buttons(buttons).Text("Выберите")

# Комбинированное использование
await yunhu.Send.Using("default").To("group", "group_id").Reply("msg_id").Buttons(buttons).Text("Ответное сообщение")
```

### Типы сообщений

```python
# Текстовое сообщение
await yunhu.Send.To("user", "user_id").Text("Простое текстовое сообщение")

# Сообщение Markdown
await yunhu.Send.To("group", "group_id").Markdown("**жирный** и *курсив*")

# Сообщение HTML
await yunhu.Send.To("group", "group_id").Html("<b>жирный</b> и <i>курсив</i>")

# Сообщение A2UI
await yunhu.Send.To("group", "group_id").A2ui({"type": "card", "content": "..."})

# Отредактировать сообщение
await yunhu.Send.To("group", "group_id").Edit("message_id", "Новое содержимое")

# Отредактировать сообщение (с указанием типа содержимого)
await yunhu.Send.To("group", "group_id").Edit("message_id", "Новое содержимое", content_type="markdown")

# Отозвать сообщение
await yunhu.Send.To("group", "group_id").Recall("message_id")

# Все медиа-сообщения ниже принимают как URL, так и бинарные данные

# Сообщение с изображением (URL)
await yunhu.Send.To("group", "group_id").Image("https://example.com/image.jpg")

# Видеосообщение
await yunhu.Send.To("group", "group_id").Video("https://example.com/video.mp4")

# Сообщение с файлом
await yunhu.Send.To("group", "group_id").File("https://example.com/document.pdf")

# Голосовое сообщение
await yunhu.Send.To("group", "group_id").Audio("https://example.com/audio.mp3")

# Сообщение со стикером (URL, ID стикера или бинарные данные)
await yunhu.Send.To("group", "group_id").Face("https://example.com/sticker.png")
```

### Сырые сообщения OneBot12

```python
# Отправка сегментов сообщений в формате OneBot12
ob12_message = [
    {"type": "text", "data": {"text": "Hello"}},
    {"type": "image", "data": {"file_id": "image_id"}}
]
await yunhu.Send.To("group", "group_id").Raw_ob12(ob12_message)
```

### Обработка заявок в друзья

WebSocket пользовательской стороны Yunhu не рассылает события заявок в друзья. По умолчанию адаптер опрашивает список заявок по каждому аккаунту (`poll_friend_requests = true`, интервал `poll_interval` секунд), сравнивает с предыдущим снимком и синтезирует стандартные события request для новых заявок:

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
    "user_nickname": "ник заявителя",
    "comment": "комментарий к заявке",
    "request_id": "applicant_user_id",  # т. е. user_id заявителя
    "yunhu_user_raw": {...}  # исходная запись заявки
}
```

Одобрение/отклонение заявок в обработчике событий (`request_id` — user_id заявителя):

```python
from ErisPulse.Core.Event import request

@request.on_friend_request()
async def friend_request_handler(event):
    # Одобрить заявку
    result = await event.approve()
    # Или отклонить заявку
    # result = await event.reject()
    # Или вызвать адаптер напрямую
    # result = await yunhu.Request("applicant_user_id").accept()

    if result.get("status") == "ok":
        print("Операция успешна")
```

Отключите опрос, если он не нужен (после отключения заявки обрабатываются только ручными вызовами API):

```toml
[YunhuUserAdapter.accounts.default]
poll_friend_requests = false
poll_interval = 60
```

## Конфигурация

Настройка в `config.toml`:

```toml
[YunhuUserAdapter]
ws_reconnect_interval = 30
ws_timeout = 70

[YunhuUserAdapter.accounts.default]
# Выберите один способ входа: token напрямую либо email + пароль (при обоих приоритет у token)
email = "your_email@example.com"
password = "your_password"
token = ""
platform = "windows"
device_id = ""
enabled = true
```

### Описание конфигурации

| Поле | Тип | По умолчанию | Описание |
|------|------|--------|------|
| `ws_reconnect_interval` | int | 30 | Интервал переподключения WebSocket (секунды) |
| `ws_timeout` | int | 70 | Таймаут WebSocket (секунды) |
| `accounts.<name>.email` | str | "" | Email для входа (альтернатива token) |
| `accounts.<name>.password` | str | "" | Пароль для входа (альтернатива token) |
| `accounts.<name>.token` | str | "" | Токен прямого входа (альтернатива email/паролю; при наличии имеет приоритет; можно получить из заголовков запросов веб-версии) |
| `accounts.<name>.platform` | str | "windows" | Платформа входа |
| `accounts.<name>.device_id` | str | "" | ID устройства (генерируется автоматически, если пусто) |
| `accounts.<name>.poll_friend_requests` | bool | true | Опрашивать ли заявки в друзья (пользовательская сторона Yunhu не рассылает события заявок) |
| `accounts.<name>.poll_interval` | int | 60 | Интервал опроса заявок в друзья (секунды) |
| `accounts.<name>.enabled` | bool | true | Включён ли аккаунт |

## Прослушивание событий

```python
from ErisPulse.Core.Event import message, command, notice

# События сообщений
@message.on_message()
async def message_handler(event):
    if event["platform"] == "yunhu_user":
        await event.reply("Echo: " + event.get_alt_message())

# Обработка команд
@command("hello", help="Отправить приветствие")
async def hello_command(event):
    await event.reply("Привет! Я пользовательский бот Yunhu.")
```

## Формат событий

### События сообщений

```python
{
    "id": "event_id",
    "time": 1234567890,
    "type": "message",
    "detail_type": "group",  # или "private"
    "platform": "yunhu_user",
    "self": {
        "platform": "yunhu_user",
        "user_id": "your_user_id"
    },
    "message": [
        {"type": "text", "data": {"text": "содержимое сообщения"}}
    ],
    "alt_message": "содержимое сообщения",
    "user_id": "sender_user_id",
    "user_nickname": "ник отправителя",
    "group_id": "group_id",   # присутствует для групповых сообщений
    "yunhu_user_raw": {...},  # исходные данные события
    "yunhu_user_raw_type": "push_message"  # исходный тип события
}
```

### Специфичные поля платформы

Все специфичные для Yunhu User поля помечены префиксом `yunhu_user_`:

- `yunhu_user_raw`: исходные данные события (содержат полные данные протокола Yunhu)
- `yunhu_user_raw_type`: исходный тип события (например, `push_message`, `edit_message` и т. д.)

## Формат ответов API

Метод адаптера `call_api` возвращает формат ответа, совместимый с OneBot12:

```python
{
    "status": "ok",  # или "failed"
    "retcode": 0,  # 0 — успех, остальные значения — коды ошибок
    "data": {...},  # данные ответа
    "message_id": "message_id",  # ID сообщения
    "message": "",  # сообщение об ошибке (пусто при успехе)
    "yunhu_user_raw": {...}  # исходные данные ответа
}
```

## Область обработки событий

Адаптер поддерживает следующие события WebSocket Yunhu:

| Исходный тип события | Тип OneBot12 | Описание |
|-------------|--------------|------|
| `push_message` | `message` | Push-сообщения (личные и групповые чаты) |
| `edit_message` | `notice` | Событие редактирования сообщения |
| `file_send_message` | `notice` | Событие обмена суперфайлами |
| `bot_board_message` | `notice` | Событие настройки доски бота |

Остальные типы событий (например, `heartbeat_ack`, `draft_input` и т. д.) игнорируются.

## Поддерживаемые detail_type OneBot12

Адаптер преобразует сообщения Yunhu в следующие типы OneBot12:

| OneBot12 detail_type | Yunhu chat_type | Описание |
|-------------------|---------------|------|
| `private` | 1 | Личное сообщение |
| `group` | 2 | Групповое сообщение |
| `bot` | 3 | Сообщение бота |

## Статус разработки

- [x] Базовая структура адаптера
- [x] Поддержка нескольких аккаунтов (декларативная конфигурация AccountConfigClass)
- [x] WebSocket-подключение и приём сообщений (через sdk.client.ws_connect)
- [x] Механизм автопереподключения
- [x] Преобразование событий (формат OneBot12)
- [x] Отправка сообщений (текст, изображения, видео, файлы, голос, Markdown, HTML, A2UI, стикеры)
- [x] Цепочные модификаторы (Reply, Buttons, At, AtAll)
- [x] Управление сообщениями (Edit, Recall)
- [x] Вход по email пользователя
- [x] Отправка сырых сообщений Raw_ob12
- [x] Единый HTTP-клиент sdk.client (прямая зависимость aiohttp удалена)
- [x] Единый WebSocket-клиент sdk.client.ws_connect (прямая зависимость websockets удалена)

## Благодарности

- [yhchatAPI](https://github.com/yh-Tpdev/yhchatAPI)
- [yh_user_sdk](https://github.com/yyyytawa-org/yh_user_sdk)

## Ссылки

- [ErisPulse](https://github.com/ErisPulse/ErisPulse)
- [ErisPulse-YunhuAdapter](https://github.com/ErisPulse/ErisPulse-YunhuAdapter)