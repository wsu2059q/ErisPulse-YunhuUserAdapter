# 更新日志

所有版本更新遵循 [语义化版本控制](https://semver.org/lang/zh-CN/) 规范。同一版本内多次修改更新既有条目为最终形态，不追加过程记录。

---

## [4.7.0] - 2026-12-13

### 修复

- 好友/群组 JSON 接口请求体对齐 yhchatAPI 文档：`friend/apply` 使用 `{chatId, chatType, remark}`，`agree-apply`/`ignore-apply` 使用 `{id, agree/ignore}`，`delete-friend` 使用 `{chatId, chatType}`，`group/invite` 逐成员 `{chatId, chatType, groupId}`，`gag-member` 使用 `gag`
- 好友申请事件 `request_id` 改为平台申请 ID（兼容按申请方 user_id 解析），`Request.accept/reject` 端到端可用
- 响应格式化兼容 JSON `{code, msg}` 响应；WS 登录失败日志附带 `banReason`

### 变更

- **行为变更**：WS 登录平台取值归一化（`mac`→`macos`、`web`→`Web`，新增 `fuchsia` 选项）
- **行为变更**：`file_send_message` 对齐官方 FileSend 结构（data 直接包含 `user_id/chat_id/chat_type/typ/data/send_did/session_id`）
- **行为变更**：protobuf 最低版本提升至 `7.35.1`（与重新生成的 pb2 gencode 一致）
- **行为变更**：`Api.get_group_info` / `get_group_member_list` 返回归一化的标准 data（此前为原始响应嵌套）；`delete_message` 参数可缺省，缺失返回 10003
- `get_supported_actions` 声明扩展

### 新增

- WS 事件：`blocked_message`、`bot_board_message_dismiss`、`invite_apply`、`live_*`、`risk_warning`、`group_live_invite_add`、通用信令（new/bye/offer/answer/candidate/leave/keepalive）与内容类型 9/10/12/13
- 入站 @ 解析（proto Content 补 `at` 字段）、`post_image_url`、`video_duration`、`live_*` 等字段；发送响应补充 `sequence` / `live_join_token`
- 标准动作：`get_user_info`、`get_friend_list`、`get_group_list`、`get_group_member_info`、`set_group_name`、`upload_file`、`get_file`
- 扩展端点：`msg/delete`、`msg/msg-forward`、`msg/a2ui-form-report`、`msg/pic-list-message-by-mid-seq`、`msg/file-download-record`；`group-tag/*` 全套；`group/msg-type-limit`、`edit-group`、`remove-bot`、`agree-invite`、`instruction-list`、`live-room`；会话已读/排序/删除；好友免打扰/删除申请；在线设备/下线设备/退出登录/个人资料/好友备注/封禁申诉
- `proto/source` 补齐官方字段口径（消息名与字段注释），`msg_pb2` / `ws_pb2` 重新生成

---

## [4.6.5] - 2026-12-11

- 声明 `min_sdk_version = "2.7.1"`：ErisPulse 低于该版本时加载期报错并跳过本适配器。
- 接入组织复用 CI 门禁（ruff + 离线测试 + 构建），清理存量 lint；生成文件 `proto/full_pb2.py` 以 ruff per-file-ignores 豁免。

## [4.6.4] - 2026-12-11

- 清除静默吞异常：WS 连接/错误帧/心跳/protobuf 坏帧、API 调用异常、好友申请轮询取消、关闭期任务取消/disconnect 事件、按钮字段与媒体解码失败等路径分级留痕（带账户/用户上下文，不打印 token 与原始帧），WS 客户端 print 改为日志；WS 最大重试/重连间隔/接收超时与心跳间隔、HTTP 默认/下载/上传超时集中为类常量（行为不变）。

## [4.6.3] - 2026/12/11

### 修复

- 登录/用户信息响应 debug 日志脱敏：`token`/`secret`/`password` 字段值掩码为 `***`（递归处理嵌套结构），不再整包打印含凭据的响应。

## [4.6.2] - 2026/12/11

### 变更

- 配置声明形态统一：账户/全局配置类分别继承 BotAccountConfig/BaseConfig，字段描述接入 I18nClass 五语言翻译键（配置键名与默认值不变）。

## [4.6.1] - 2026/11/10

### 变更

- 基线协议标准化对齐。

### 修复

- AtAll 修饰降级与显式文件名传递。

## [4.5.1] - 2026/11/05

### 新增

- 配置面板：已配置 token 时禁用邮箱/密码输入。

## [4.4.1] - 2026/10/26

### 修复

- mention alt 渲染兜底（user_id 缺失省略该段，不输出空@）。

## [4.4.0]

### 新增

- 合并转发 MergeForward 折叠 HTML 与 node 段解析。

> 更早历史见 git 提交记录与 GitHub Releases。
