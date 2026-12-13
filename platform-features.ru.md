[English](platform-features.en.md) | [简体中文](platform-features.md) | [繁體中文](platform-features.zh-TW.md) | [日本語](platform-features.ja.md) | [Русский](platform-features.ru.md)

# Возможности платформы Yunhu User

YunhuUserAdapter — адаптер на протоколе пользовательских аккаунтов Yunhu: вход по email-аккаунту пользователя, приём событий через WebSocket, единые интерфейсы обработки событий и операций с сообщениями.

---

## Информация о документе

- Версия модуля: 4.7.0
- Мейнтейнер: wsu2059
- Последнее обновление: 2026-12-13

## Основная информация

- О платформе: Yunhu — корпоративная платформа мгновенных сообщений; этот адаптер взаимодействует с ней через **пользовательский аккаунт** (не аккаунт бота)
- Имя адаптера: YunhuUserAdapter
- Поддержка нескольких аккаунтов: несколько пользовательских аккаунтов идентифицируются по имени и настраиваются
- Цепочные модификаторы: поддерживаются цепочные методы-модификаторы, такие как `.Reply()`
- Совместимость с OneBot12: поддерживается отправка сообщений в формате OneBot12
- Коммуникация: token получается входом по email; события принимаются через WebSocket; сообщения отправляются по HTTP + Protobuf
- Типы сессий: личный чат (user), групповой чат (group), сессия бота (chat_type=3, с 4.6.1 отображается в `private`)

## Обновление парадигмы v5 (4.2.0)

- **Наследование BaseConverter**; **принадлежность задач spawn_background** (задача прослушивания WS)
- **Полный набор пользовательского API** (на базе yhchatAPI full.proto / эндпоинтов v1, protobuf over HTTP):
  - Пользователь: get_user / edit_nickname / edit_avatar
  - Друзья: адресная книга / список заявок / заявка / согласие / игнорирование / удаление
  - Группы: информация о группе / список участников / создание / роспуск / приглашение / исключение / мут / список ботов
  - Сессии: список сессий; сообщения: список / отзыв / отчёт о кнопках
- **Мягкая зависимость от фреймворка**: обнаружение ErisPulse>=2.7.1 во время выполнения с уведомлением; лог версии при запуске

## Обновление протокола и контрактов v4.7.0

- **Тела запросов приведены к документации yhchatAPI**: `friend/apply` → `{chatId, chatType, remark}`; `agree-apply`/`ignore-apply` → `{id, agree/ignore}`; `delete-friend` → `{chatId, chatType}`; `group/invite` для каждого участника `{chatId, chatType, groupId}`; `gag-member` → `gag`
- **request_id заявки в друзья**: синтезированные события используют ID заявки платформы (разрешение по user_id заявителя оставлено как резерв); `Request.accept/reject` работает end-to-end
- **Платформа WS-логина**: значения нормализуются (`mac`→`macos`, `web`→`Web`, добавлена `fuchsia`)
- **События WS**: `blocked_message`, `bot_board_message_dismiss`, `invite_apply`, `live_*`, `risk_warning`, `group_live_invite_add`, общая сигнализация
- **Поля сообщений**: входящие @ (Content `at`), `post_image_url`, `video_duration`, `live_*`; ответ отправки дополнен `sequence` / `live_join_token`
- **Стандартные действия**: добавлены `get_user_info`, `get_friend_list`, `get_group_list`, `get_group_member_info`, `set_group_name`, `upload_file`, `get_file`; `get_group_info` / `get_group_member_list` возвращают нормализованные data
- **Расширения эндпоинтов**: удаление/пересылка сообщений/A2UI-отчёт/список изображений/запись скачивания, полный набор групповых тегов, лимит типов сообщений/редактирование группы/удаление бота/согласие на приглашение/список команд/голосовая комната, прочитано/сортировка/удаление диалогов, уведомления/удаление заявок, онлайн-устройства/офлайн/выход/профиль/заметки/апелляция

## Список подключённых возможностей платформы

### Приём событий (WebSocket, кодирование protobuf)

| WS cmd | Событие | Описание |
|--------|------|------|
| `push_message` | `message` | Сообщения личных/групповых/бот-сессий (текст/HTML/Markdown/изображения/видео/голос/файлы/стикеры/формы/статьи/наклейки/кнопки/A2UI) |
| `edit_message` | `notice` (`message_edit`) | Уведомление о редактировании сообщения |
| `file_send_message` | `notice` (`yunhu_user_file_send`) | Обмен суперфайлами |
| `bot_board_message` | `notice` (`yunhu_user_bot_board`) | Доска объявлений бота (action=set) |
| `bot_board_message_dismiss` | `notice` (`yunhu_user_bot_board`) | Отмена доски (action=dismiss) |
| `blocked_message` | `notice` (`yunhu_user_blocked_message`) | Заблокированное/запрещённое сообщение |
| `invite_apply` | `notice` (`yunhu_user_invite_apply`) | Кто-то пригласил меня (только статус) |
| `live_*` | `notice` (`yunhu_user_live`) | События аудио/видеозвонков |
| `risk_warning` | `notice` (`yunhu_user_risk_warning`) | Предупреждение о риске |
| `group_live_invite_add` | `notice` (`yunhu_user_live_invite`) | Групповое голосовое приглашение |
| `new`/`bye`/`offer`/`answer`/`candidate`/`leave`/`keepalive` | `notice` (`yunhu_user_signal`) | Общая сигнализация |

### Сопоставление методов Api DSL (YunhuHTTPClient → эндпоинты пользовательского API v1)

| Категория | Метод Api | Эндпоинт | Описание |
|------|---------|------|------|
| Аккаунт | `get_self_info()` | `/user/info` | Информация о вошедшем пользователе (ник/аватар/user_id) |
| Пользователь | `get_user(user_id)` | `/user/get-user` | Подробная информация о пользователе |
| Пользователь | `edit_nickname(nickname)` | `/user/edit-nickname` | Изменить свой ник |
| Пользователь | `edit_avatar(url)` | `/user/edit-avatar` | Изменить свой аватар |
| Друзья | `get_friend_address_book(md5)` | `/friend/address-book-list` | Адресная книга (курсорная пагинация) |
| Друзья | `get_friend_requests()` | `/friend/request-list` | Список заявок в друзья/в группы |
| Друзья | `friend_apply(user_id, desc, chat_type=1)` | `/friend/apply` | Заявка (chatId/chatType/remark) |
| Друзья | `friend_agree_apply(id)` / `friend_handle_apply(id, agree)` | `/friend/agree-apply` | Обработка по ID заявки платформы |
| Друзья | `friend_ignore_apply(id)` / `friend_ignore_apply_by_id(id)` | `/friend/ignore-apply` | Игнорировать заявку |
| Друзья | `friend_delete(user_id, chat_type=1)` | `/friend/delete-friend` | Удалить друга/группу/бота |
| Группы | `get_group_info(group_id)` | `/group/info` | Информация о группе |
| Группы | `get_group_member_list(group_id)` | `/group/list-member` | Список участников группы (поддержка ключевых слов) |
| Группы | `create_group(name, ...)` | `/group/create-group` | Создать группу |
| Группы | `dismiss_group(group_id)` | `/group/dismiss-group` | Распустить группу |
| Группы | `group_invite(group_id, user_ids, chat_type=1)` | `/group/invite` | Приглашение по одному участнику |
| Группы | `group_remove_member(group_id, user_id)` | `/group/remove-member` | Исключить участника группы |
| Группы | `group_gag_member(group_id, user_id, секунды)` | `/group/gag-member` | Замутить участника (поле `gag`, 0=снять) |
| Группы | `get_group_bot_list(group_id)` | `/group/bot-list` | Список ботов в группе |
| Сессии | `get_conversation_list(md5)` | `/conversation/list` | Список сессий (курсорная пагинация) |
| Сообщения | `get_message_list(chat_id, chat_type, ...)` | `/msg/list-message` | Список сообщений (варианты пагинации см. в HTTP-клиенте) |
| Сообщения | `delete_message(msg_id, chat_id, chat_type)` | `/msg/recall-msg` | Отозвать сообщение (пакетный отзыв см. в HTTP-клиенте) |
| Сообщения | `button_report(...)` | `/msg/button-report` | Отчёт о нажатии кнопки |
| Мета-действия | `get_status` / `get_version` / `get_supported_actions` | - | Рабочее состояние/версия/поддерживаемые действия |

### Ещё не подключено (эндпоинты известны, сообщения full.proto полны, расширяется по необходимости)

- Пользователь: вход по коду подтверждения, медали, записи золотых бобов, привязка телефона/email, настройки уведомлений, хранение пользовательских данных
- Друзья: режим «не беспокоить» (no-notify), удаление записей заявок
- Группы: список команд, категории, рекомендации,комнаты прямых трансляций, редактирование информации о группе/ника в группе/ключевых слов, автоодобрение вступления, ограничения файлов группы, SSE событий
- Сессии: закрепление/сортировка/удаление, «не беспокоить»
- Сообщения: пересылка, отправка A2UI, получение изображений из списка сообщений, записи скачивания файлов
- Теги групп: list / relate / relate-cancel / create / edit / delete / members (эндпоинты `/group-tag/*`)

> Способ расширения: добавить методы в `YunhuHTTPClient` по существующему шаблону (универсальные обёртки `_proto_request` / `_json_request`), затем открыть их в классе `Api`. Определения эндпоинтов и сообщений: `yhchatAPI/src/api/v1/*.md` и `yhchatAPI/src/full.proto`.

### Примеры пользовательского API

```python
from ErisPulse import sdk
yunhu_user = sdk.adapter.get("yunhu_user")

result = await yunhu_user.Api.get_self_info()
result = await yunhu_user.Api.get_friend_requests()          # Список заявок в друзья
await yunhu_user.Api.friend_agree_apply(user_id)             # Принять заявку в друзья
result = await yunhu_user.Api.get_group_member_list(group_id)
result = await yunhu_user.Api.get_conversation_list()        # Список сессий
await yunhu_user.Api.delete_message(msg_id, chat_id, chat_type)  # Отзыв
```

## Обработка заявок в друзья (новое в 4.6.0)

WebSocket пользовательской стороны Yunhu **не рассылает события заявок в друзья**. По умолчанию адаптер включает опрос списка заявок и синтезирует стандартные события запросов (следуя спецификации действий запросов):

- **Конфигурация аккаунта**: `poll_friend_requests = true` (включено по умолчанию), `poll_interval = 60` (интервал опроса в секундах, минимум 5); `false` отключает опрос
- **Логика опроса**: с заданным интервалом получать `/friend/request-list`, выделять diff **новые заявки** и синтезировать стандартные события request:
  - `type="request"`, `detail_type="friend"`
  - `request_id` = **ID заявки платформы** (разрешение по user_id заявителя оставлено как резерв)
  - `user_nickname` / `comment` берутся из профиля заявки; исходная запись сохраняется в `yunhu_user_raw`
- **Дедупликация событий**: уже обработанные заявки не порождают повторных событий

### Одобрение на стороне модуля (через события)

```python
from ErisPulse.Core.Event import request

@request.on_friend_request()
async def handle_friend_request(event):
    if event.get("platform") != "yunhu_user":
        return

    applicant = event.get("user_id")
    nickname = event.get("user_nickname", "")
    comment = event.get("comment", "")
    print(f"Заявка в друзья: {nickname}({applicant}) комментарий: {comment}")

    # Принять заявку в друзья (accept = согласие на дружбу)
    await event.approve()
    # Или игнорировать заявку (reject = игнорирование)
    # await event.reject()
```

### Прямой вызов адаптера (Request DSL)

```python
from ErisPulse.Core import adapter
yunhu_user = adapter.get("yunhu_user")

# request_id — это user_id заявителя
await yunhu_user.Request("user_id_заявителя").accept()   # accept = согласие на дружбу
await yunhu_user.Request("user_id_заявителя").reject()   # reject = игнорирование заявки

# Несколько аккаунтов: одобрение через указанный аккаунт
await yunhu_user.Request("user_id_заявителя").Using("default").accept()
```

> `accept()` внутри вызывает `/friend/agree-apply`, `reject()` вызывает `/friend/ignore-apply`; оба возвращают стандартные ответы (`status` / `retcode` / `message` / `yunhu_user_raw`).

## Приведение к стандарту (4.6.1)

Структуры ответов и коды ошибок следуют спецификации ответов API.

### Стандартные ответы

Все 20 методов Api DSL единообразно возвращают стандартные ответы: `status` / `retcode` / `data` / `message_id` / `message`; исходные данные платформы присутствуют и в `data`, и в `yunhu_user_raw` верхнего уровня. Исходные данные `get_self_info` перенесены в `yunhu_user_raw` верхнего уровня ответа.

### Спецификация кодов ошибок

| retcode | Значение | Описание |
|---------|------|------|
| 0 | Успех | — |
| 33001 | Сетевая ошибка | Исключения класса соединений HTTP/WS |
| 34100 | Ошибка платформы | Пользовательская сторона Yunhu вернула ошибку; исходный ответ сохраняется в `yunhu_user_raw` |
| 10002 | Не поддерживается | Стандартные действия без соответствующей возможности платформы |
| 10003 | Ошибка параметров | Отсутствует request_id, нет доступного аккаунта и т. п. |

### Исправления полей событий

- **`chat_type=3` (сессия бота) отображается в `private`** (прежний `"bot"` — нестандартный тип приёма; исходный chat_type сохраняется в `yunhu_user_raw`)
- **id событий `edit_message` получают префикс `edit:`**: больше не совпадают с id событий создания и не поглощаются дедупликацией ниже по потоку
- **`message_id` присутствует всегда**: пустая строка при отсутствии
- **`time` события использует собственную метку времени сообщения** (секунды), а не единообразно момент обработки адаптером

### Аккаунты и мультиаккаунтность

- `call_api` поддерживает двойную совместимость полей аккаунта: `account_id` (стандартное имя) / `_account_id` (старое имя); фреймворк ApiDSL (`Api.Using(...)`) адаптируется автоматически
- `Send` читает `send_context` (фолбэк аккаунта события): при вызове `Send` из контекста события по умолчанию используется исходный аккаунт
- Для ответов на события рекомендуется напрямую использовать `event.reply()` — автоматическая маршрутизация на принявший аккаунт

---

## Поддерживаемые типы отправляемых сообщений

Все методы отправки используют цепочный синтаксис, например:
```python
from ErisPulse.Core import adapter
yunhu_user = adapter.get("yunhu_user")

await yunhu_user.Send.To("user", user_id).Text("Hello World!")
```

Поддерживаемые типы отправки:
- `.Text(text: str, buttons: Optional[List] = None)`: отправить простое текстовое сообщение.
- `.Html(html: str, buttons: Optional[List] = None)`: отправить сообщение в формате HTML.
- `.Markdown(markdown: str, buttons: Optional[List] = None)`: отправить сообщение в формате Markdown.
- `.MergeForward(nodes, title="合并聊天记录")`: отправить объединённое пересланное сообщение (заголовок по умолчанию — литерал «合并聊天记录», т. е. «объединённая история чата»; рендерится как сворачиваемая HTML-карточка `<details>`, отправляется по HTML-каналу msg_type=8).
- `.Image(file: Union[str, bytes], buttons: Optional[List] = None)`: отправить изображение; поддерживает URL, локальный путь или бинарные данные.
- `.Video(file: Union[str, bytes], buttons: Optional[List] = None)`: отправить видео; поддерживает URL, локальный путь или бинарные данные.
- `.Audio(file: Union[str, bytes], buttons: Optional[List] = None)`: отправить голосовое сообщение; поддерживает URL, локальный путь или бинарные данные; длительность аудио определяется автоматически.
- `.Voice(file: Union[str, bytes], buttons: Optional[List] = None)`: псевдоним `.Audio()`.
- `.File(file: Union[str, bytes], file_name: Optional[str] = None, buttons: Optional[List] = None)`: отправить файл; поддерживает URL, локальный путь или бинарные данные.
- `.Face(file: Union[str, bytes], buttons: Optional[List] = None)`: отправить стикер/наклейку; поддерживает ID наклейки, URL наклейки или бинарные данные изображения.
- `.A2ui(a2ui_data: Union[str, Dict, List], buttons: Optional[List] = None)`: отправить сообщение A2UI (тип сообщения 14); JSON-данные A2UI помещаются в поле text для отправки.
- `.Edit(msg_id: str, text: str, content_type: str = "text")`: отредактировать существующее сообщение.
- `.Recall(msg_id: str)`: отозвать сообщение.
- `.Raw_ob12(message: Union[List, Dict])`: отправить сообщение в формате OneBot12.

### Обработка медиафайлов

Все типы медиа (изображения, видео, аудио, файлы) поддерживают следующие формы ввода:
- **URL**: `"https://example.com/image.jpg"` — автоматически скачивается, затем загружается
- **Локальный путь**: `"/path/to/file.jpg"` — автоматически читается, затем загружается
- **Бинарные данные**: `open("file.jpg", "rb").read()` — загружаются напрямую

Медиафайлы автоматически загружаются в облачное хранилище Qiniu со следующими возможностями:
- Тип файла и MIME определяются автоматически через библиотеку `filetype`
- Размер файла вычисляется автоматически
- Длительность аудио определяется автоматически (поддерживаются форматы MP3, MP4/M4A)

### Описание параметра кнопок

Параметр `buttons` — вложенный список, описывающий раскладку и поведение кнопок. Каждый объект кнопки содержит:

| Поле | Тип | Обязательно | Описание |
|--------------|--------|----------|----------------------------------------------------------------------|
| `text` | string | Да | Текст на кнопке |
| `actionType` | int | Да | Тип действия:<br>`1`: переход по URL<br>`2`: копирование<br>`3`: отчёт о нажатии |
| `url` | string | Нет | Используется при `actionType=1`; целевой URL перехода |
| `value` | string | Нет | При `actionType=2` это значение копируется в буфер обмена<br>При `actionType=3` это значение отправляется подписчику |

Пример:
```python
buttons = [
    [
        {"text": "Копировать", "actionType": 2, "value": "xxxx"},
        {"text": "Перейти по клику", "actionType": 1, "url": "http://www.baidu.com"},
        {"text": "Отчёт о событии", "actionType": 3, "value": "xxxxx"}
    ]
]
await yunhu_user.Send.To("user", user_id).Buttons(buttons).Text("Сообщение с кнопками")
```

### Цепочные методы-модификаторы (комбинируются)

Цепочные модификаторы возвращают `self`, поддерживают цепочки вызовов и должны вызываться перед финальным методом отправки:

- `.Reply(message_id: str)`: ответить на указанное сообщение.
- `.At(user_id: str)`: @ указанного пользователя (текстовая форма @user_id).
- `.AtAll()`: @ всех (псевдо-@всех; отправляет текст @all).
- `.Buttons(buttons: List)`: добавить кнопки.

> **Внимание:** поскольку пользовательские аккаунты особенные, @всех работает даже без прав администратора, но `AtAll()` здесь лишь отправляет текст «@всех» — это псевдо-@всех.

### Примеры цепочек

```python
# Базовая отправка
await yunhu_user.Send.To("user", user_id).Text("Hello")

# Ответ на сообщение
await yunhu_user.Send.To("group", group_id).Reply(msg_id).Text("Ответное сообщение")

# Ответ + кнопки
await yunhu_user.Send.To("group", group_id).Reply(msg_id).Buttons(buttons).Text("Сообщение с ответом и кнопками")

# Указанный аккаунт + ответ + кнопки
await yunhu_user.Send.Using("default").To("group", group_id).Reply(msg_id).Buttons(buttons).Text("Полная цепочка вызовов")
```

### Поддержка сообщений OneBot12

Адаптер поддерживает отправку сообщений в формате OneBot12 для межплатформенной совместимости:

- `.Raw_ob12(message: List[Dict], **kwargs)`: отправить сообщение в формате OneBot12.

```python
# Отправка сообщения в формате OneBot12
ob12_msg = [{"type": "text", "data": {"text": "Hello"}}]
await yunhu_user.Send.To("user", user_id).Raw_ob12(ob12_msg)

# Вместе с цепочными модификаторами
ob12_msg = [{"type": "text", "data": {"text": "Ответное сообщение"}}]
await yunhu_user.Send.To("group", group_id).Reply(msg_id).Raw_ob12(ob12_msg)
```

Raw_ob12 автоматически группирует смешанные сегменты сообщений:
- Типы `text`, `mention` могут объединяться в одну группу для отправки
- `image`, `video`, `audio`, `file`, `face`, `markdown`, `html`, `a2ui` и т. д. образуют отдельные группы
- `reply` может прикрепляться к любой группе

## Возвращаемые значения методов отправки

Все методы отправки возвращают объект Task, который можно напрямую await для получения результата. Результаты следуют стандартизированной спецификации возвратов адаптеров ErisPulse:

```python
{
    "status": "ok",           // Статус выполнения
    "retcode": 0,             // Код возврата
    "data": {...},            // Данные ответа
    "message_id": "123456",   // ID сообщения
    "message": "",            // Сообщение об ошибке
    "yunhu_user_raw": {...}   // Исходные данные ответа
}
```

## Специфичные типы событий платформы

Перед использованием этих возможностей проверяйте `platform == "yunhu_user"`.

### Ключевые отличия

1. Специфичные типы событий:
    - Обмен суперфайлами: `yunhu_user_file_send`
    - Доска объявлений бота: `yunhu_user_bot_board`
    - Уведомление о редактировании сообщения: `message_edit`
    - Уведомление об удалении сообщения: `message_delete` (отзыв)
2. Специфичные типы сегментов сообщений:
    - Сегмент формы: `yunhu_user_form`
    - Сегмент статьи: `yunhu_user_post`
    - Сегмент наклейки: `yunhu_user_sticker`
    - Сегмент кнопок: `yunhu_user_button`
    - Сегмент A2UI: `a2ui`
3. Поля расширений:
    - Все специфичные поля помечены префиксом `yunhu_user_`
    - Исходные данные сохраняются в поле `yunhu_user_raw`
    - Исходный тип события записывается в поле `yunhu_user_raw_type`
    - В личных чатах `self.user_id` — ID текущего вошедшего пользователя

### Поддерживаемые исходные типы событий

| Исходный тип события | Тип OneBot12 | Описание |
|-------------|--------------|------|
| `push_message` | `message` | Push-сообщения (личные, групповые, бот-сессии) |
| `edit_message` | `notice` (`message_edit`) | Событие редактирования сообщения |
| `file_send_message` | `notice` (`yunhu_user_file_send`) | Событие обмена суперфайлами |
| `bot_board_message` | `notice` (`yunhu_user_bot_board`) | Событие доски объявлений бота |

> Остальные типы событий (например, `heartbeat_ack`, `draft_input`, `stream_message` и т. д.) игнорируются.

### Поддерживаемые detail_type OneBot12

| OneBot12 detail_type | Yunhu chat_type | Описание |
|---------------------|---------------|------|
| `private` | 1 | Личное сообщение |
| `group` | 2 | Групповое сообщение |
| `private` | 3 | Сессия бота (с 4.6.1 отображается в `private`; прежний `"bot"` нестандартен; исходный chat_type сохраняется в `yunhu_user_raw`) |

### Пример события сообщения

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
        {"type": "text", "data": {"text": "содержимое сообщения"}}
    ],
    "alt_message": "содержимое сообщения",
    "user_id": "sender_user_id",
    "user_nickname": "ник отправителя",
    "group_id": "group_id",
    "message_id": "msg_id",
    "yunhu_user_raw": {...},
    "yunhu_user_raw_type": "push_message"
}
```

### Пример уведомления о редактировании сообщения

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
    "user_nickname": "ник отправителя",
    "edit_time": 1234567890,
    "group_id": "group_id",
    "yunhu_user_raw": {...},
    "yunhu_user_raw_type": "edit_message"
}
```

### Пример события обмена суперфайлами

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
        "send_user_id": "ID отправителя",
        "user_id": "ID пользователя-получателя",
        "send_type": "тип отправки",
        "data": "данные файла"
    },
    "yunhu_user_raw": {...},
    "yunhu_user_raw_type": "file_send_message"
}
```

### Пример события доски объявлений бота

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
    "bot_name": "имя бота",
    "yunhu_user_bot_board": {
        "bot_id": "bot_id",
        "chat_id": "chat_id",
        "chat_type": 1,
        "content": "содержимое объявления",
        "content_type": 1,
        "last_update_time": 1234567890
    },
    "yunhu_user_raw": {...},
    "yunhu_user_raw_type": "bot_board_message"
}
```

### Пример обработки событий

```python
from ErisPulse.Core.Event import message, notice

@message.on_message()
async def handle_yunhu_user_message(event):
    """Обработка пользовательских сообщений Yunhu"""
    if event.get("platform") != "yunhu_user":
        return
    
    user_id = event.get("user_id", "")
    user_nickname = event.get("user_nickname", "")
    alt_message = event.get("alt_message", "")
    
    print(f"Пользователь {user_nickname}({user_id}): {alt_message}")
    
    # Проверка специфичных типов сегментов
    for segment in event.get("message", []):
        seg_type = segment.get("type", "")
        
        if seg_type == "yunhu_user_form":
            form_data = segment["data"]["form"]
            print(f"Получено сообщение-форма: {form_data}")
        
        elif seg_type == "yunhu_user_post":
            post_data = segment["data"]
            print(f"Получено сообщение-статья: {post_data.get('post_title', '')}")
        
        elif seg_type == "yunhu_user_sticker":
            sticker_url = segment["data"]["file_id"]
            print(f"Получено сообщение-наклейка: {sticker_url}")
        
        elif seg_type == "yunhu_user_button":
            buttons = segment["data"]["buttons"]
            print(f"Сообщение содержит кнопки: {buttons}")
        
        elif seg_type == "a2ui":
            a2ui_data = segment["data"]["a2ui"]
            print(f"Получено сообщение A2UI: {a2ui_data}")
    
    # Автоответ через event.reply()
    await event.reply(f"Echo: {alt_message}")

@notice.on_notice()
async def handle_yunhu_user_notice(event):
    """Обработка событий уведомлений Yunhu User"""
    if event.get("platform") != "yunhu_user":
        return
    
    detail_type = event.get("detail_type", "")
    
    if detail_type == "message_edit":
        message_id = event.get("message_id", "")
        user_nickname = event.get("user_nickname", "")
        edit_time = event.get("edit_time", 0)
        print(f"Пользователь {user_nickname} отредактировал сообщение {message_id}")
    
    elif detail_type == "yunhu_user_file_send":
        file_data = event.get("yunhu_user_file_send", {})
        print(f"Получен обмен суперфайлами: {file_data}")
    
    elif detail_type == "yunhu_user_bot_board":
        board_data = event.get("yunhu_user_bot_board", {})
        bot_name = event.get("bot_name", "")
        print(f"Бот {bot_name} опубликовал объявление: {board_data.get('content', '')}")
```

## Описание полей расширений

- Все специфичные поля помечены префиксом `yunhu_user_` во избежание конфликтов со стандартными полями
- Исходные данные сохраняются в поле `yunhu_user_raw` для доступа к полным исходным данным платформы Yunhu
- Исходный тип события записывается в поле `yunhu_user_raw_type` (например, `push_message`, `edit_message` и т. д.)
- `self.user_id` — ID текущего вошедшего пользователя (берётся из ответа входа)
- Данные обмена суперфайлами предоставляются через поле `yunhu_user_file_send`
- Данные доски объявлений бота предоставляются через поле `yunhu_user_bot_board`

### Специфичные типы сегментов сообщений

#### Сегмент формы (yunhu_user_form)

При content_type = 5 тип сегмента — `yunhu_user_form`:

```json
{
    "type": "yunhu_user_form",
    "data": {
        "form": "данные формы"
    }
}
```

#### Сегмент статьи (yunhu_user_post)

При content_type = 6 тип сегмента — `yunhu_user_post`:

```json
{
    "type": "yunhu_user_post",
    "data": {
        "post_id": "ID статьи",
        "post_title": "заголовок статьи",
        "post_content": "содержимое статьи"
    }
}
```

| Поле | Тип | Описание |
|------|------|------|
| `post_id` | string | Уникальный идентификатор статьи |
| `post_title` | string | Заголовок статьи |
| `post_content` | string | Содержимое статьи |

#### Сегмент наклейки (yunhu_user_sticker)

При content_type = 7 тип сегмента — `yunhu_user_sticker`:

```json
{
    "type": "yunhu_user_sticker",
    "data": {
        "file_id": "URL изображения наклейки"
    }
}
```

| Поле | Тип | Описание |
|------|------|------|
| `file_id` | string | URL изображения наклейки |

#### Сегмент кнопок (yunhu_user_button)

Если сообщение содержит кнопки, добавляется сегмент `yunhu_user_button`:

```json
{
    "type": "yunhu_user_button",
    "data": {
        "buttons": [[{"text": "текст кнопки", "actionType": 3, "value": "значение"}]]
    }
}
```

#### Сегмент A2UI (a2ui)

При content_type = 14 тип сегмента — `a2ui`:

```json
{
    "type": "a2ui",
    "data": {
        "a2ui": "JSON-данные A2UI"
    }
}
```

---

## Конфигурация нескольких аккаунтов

### Описание конфигурации

YunhuUserAdapter поддерживает одновременную настройку и работу нескольких пользовательских аккаунтов.

```toml
# config.toml
[YunhuUserAdapter]
ws_reconnect_interval = 30  # Интервал переподключения WebSocket (секунды)
ws_timeout = 70             # Таймаут WebSocket (секунды)

[YunhuUserAdapter.accounts.default]
email = "user1@example.com"  # Email пользователя (обязательно)
password = "password1"       # Пароль пользователя (обязательно)
platform = "windows"         # Платформа входа (опционально, по умолчанию windows)
device_id = ""               # ID устройства (опционально, генерируется автоматически, если пусто)
poll_friend_requests = true  # Опрос заявок в друзья (опционально, по умолчанию true)
poll_interval = 60           # Интервал опроса заявок в друзья (секунды, опционально, по умолчанию 60)
enabled = true               # Включён ли аккаунт (опционально, по умолчанию true)

[YunhuUserAdapter.accounts.account2]
email = "user2@example.com"
password = "password2"
platform = "android"
device_id = "fixed_device_id_2"
enabled = true
```

**Описание параметров:**
- `email`: email пользователя (обязательно), используется для входа на платформу Yunhu
- `password`: пароль пользователя (обязательно)
- `platform`: идентификатор платформы входа (опционально, по умолчанию `windows`); допустимые значения: `windows`, `macos`, `linux`, `ios`, `android`
- `device_id`: ID устройства (опционально, генерируется автоматически, если пусто); рекомендуется фиксированное значение для согласованности сессии
- `poll_friend_requests`: опрашивать ли заявки в друзья (опционально, по умолчанию `true`; см. «Обработка заявок в друзья»)
- `poll_interval`: интервал опроса заявок в друзья (секунды, опционально, по умолчанию 60, минимум 5)
- `enabled`: включён ли этот аккаунт (опционально, по умолчанию `true`)

**Конфигурация уровня адаптера:**
- `ws_reconnect_interval`: интервал переподключения WebSocket (секунды, по умолчанию 30)
- `ws_timeout`: таймаут WebSocket (секунды, по умолчанию 70)

**Важные замечания:**
1. Адаптер получает token входом по email, затем принимает события через WebSocket
2. После разрыва WebSocket автоматически переподключается, не более 3 попыток
3. Рекомендуется фиксированный `device_id` для каждого аккаунта ради согласованности сессии
4. Неизменённые шаблонные аккаунты (email и пароль по умолчанию) автоматически пропускаются

### Указание аккаунта через Send DSL

Метод `Using()` позволяет выбрать, какой аккаунт отправляет сообщение. Он принимает два вида аргументов:
- **Имя аккаунта**: имя аккаунта в конфигурации (например, `default`, `account2`)
- **user_id**: ID пользователя, полученный после входа

```python
from ErisPulse.Core import adapter
yunhu_user = adapter.get("yunhu_user")

# Отправка с указанием имени аккаунта
await yunhu_user.Send.Using("default").To("user", "user123").Text("Hello from account1!")

# Отправка с указанием user_id (автоматическое сопоставление с аккаунтом)
await yunhu_user.Send.Using("user_id_here").To("group", "group456").Text("Hello from user!")

# Без указания используется первый включённый аккаунт
await yunhu_user.Send.To("user", "user123").Text("Hello from default account!")
```

> **Подсказка:** при использовании `user_id` система автоматически находит соответствующий аккаунт в конфигурации. Это особенно полезно при ответах на события: можно напрямую использовать `event["self"]["user_id"]` для ответа через тот же аккаунт.

### Идентификация аккаунта в событиях

Полученные события автоматически содержат информацию об ID пользователя:

```python
from ErisPulse.Core.Event import message

@message.on_message()
async def handle_message(event):
    if event["platform"] == "yunhu_user":
        # Получить ID текущего вошедшего пользователя
        my_user_id = event["self"]["user_id"]
        print(f"Сообщение от аккаунта: {my_user_id}")
        
        # Ответ через тот же аккаунт
        yunhu_user = adapter.get("yunhu_user")
        await yunhu_user.Send.Using(my_user_id).To(
            event["detail_type"],
            event["user_id"] if event["detail_type"] == "private" else event["group_id"]
        ).Text("Ответное сообщение")
```

### Информация в логах

Адаптер автоматически включает информацию об аккаунте в логи для отладки и трассировки:

```
[INFO] Аккаунт default (user1@example.com) вошёл успешно, ID пользователя: 12345678
[INFO] Задача прослушивания WebSocket аккаунта default запущена
[INFO] Аккаунт account2 (user2@example.com) вошёл успешно, ID пользователя: 87654321
```

### Интерфейсы управления

```python
# Получить информацию обо всех аккаунтах
accounts = yunhu_user.accounts
# Формат возврата: {"default": {"name": "default", "email": "...", "token": "...", "user_id": "...", ...}, ...}

# Проверить, включены ли аккаунты
for account_name, account_config in yunhu_user._account_configs.items():
    print(f"{account_name}: enabled={account_config.enabled}")

# Получить HTTP-клиент по имени аккаунта
http_client = yunhu_user._get_http_client("default")

# Найти аккаунт по user_id
account_name = yunhu_user._get_account_by_user_id("12345678")
```

## Вызовы API

Адаптер предоставляет метод `call_api` для прямых вызовов API платформы:

```python
# Отправить сообщение
result = await yunhu_user.call_api("/send", 
    target_type="group", 
    target_id="group_id",
    account_id="default",
    message={"text": "Hello", "msg_type": 1}
)

# Отредактировать сообщение
result = await yunhu_user.call_api("/edit",
    target_type="group",
    target_id="group_id",
    msg_id="msg_id",
    text="Новое содержимое",
    content_type="text"
)

# Отозвать сообщение
result = await yunhu_user.call_api("/recall",
    target_type="group",
    target_id="group_id",
    msg_id="msg_id"
)

# Пакетный отзыв сообщений
result = await yunhu_user.call_api("/recall_batch",
    target_type="group",
    target_id="group_id",
    msg_id_list=["msg_id_1", "msg_id_2"]
)

# Получить список сообщений
result = await yunhu_user.call_api("/list",
    chat_id="group_id",
    chat_type=2,
    msg_count=10,
    msg_id=""
)

# Получить записи редактирования сообщения
result = await yunhu_user.call_api("/list_edit_record",
    msg_id="msg_id",
    size=10,
    page=1
)

# Отчёт о событии кнопки
result = await yunhu_user.call_api("/button_report",
    chat_id="group_id",
    chat_type=2,
    msg_id="msg_id",
    user_id="user_id",
    button_value="button_value"
)
```

**Поддерживаемые эндпоинты API:**

| Эндпоинт | Описание |
|------|------|
| `/send` | Отправить сообщение |
| `/edit` | Отредактировать сообщение |
| `/recall` | Отозвать сообщение |
| `/recall_batch` | Пакетный отзыв сообщений |
| `/list` | Получить список сообщений |
| `/list_by_seq` | Получить сообщения по последовательности |
| `/list_by_mid_seq` | Получить сообщения по ID сообщения и последовательности |
| `/list_edit_record` | Получить записи редактирования сообщения |
| `/button_report` | Отчёт о событии кнопки |