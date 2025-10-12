# WorkTool APP 与后端交互逻辑详解

> **文档说明**：本文档详细分析 WorkTool APP 与后端服务器的 WebSocket 通信协议、数据格式和交互流程  
> **创建日期**：2025-10-12

---

## 目录

- [1. 通信架构概述](#1-通信架构概述)
- [2. WebSocket 连接机制](#2-websocket-连接机制)
- [3. 数据包格式规范](#3-数据包格式规范)
- [4. APP → 后端：消息上报](#4-app--后端消息上报)
- [5. 后端 → APP：指令下发](#5-后端--app指令下发)
- [6. 完整交互流程](#6-完整交互流程)
- [7. Handler 层实现指南](#7-handler-层实现指南)

---

## 1. 通信架构概述

### 1.1 通信方式

```
┌─────────────────────────────────────────┐
│  WorkTool APP (Android)                  │
│  - WebSocket 客户端                      │
│  - 企业微信自动化控制                     │
│  - 消息采集与发送                        │
└──────────────┬──────────────────────────┘
               │ WebSocket (ws://)
               │ 长连接 + 心跳保活
               ↓
┌─────────────────────────────────────────┐
│  后端服务 (qywx_ai_bot)                  │
│  - Tornado WebSocket Handler             │
│  - 接收消息并创建 Task                    │
│  - 发送控制指令到 APP                     │
└─────────────────────────────────────────┘
```

### 1.2 核心特性

| 特性 | 说明 |
|------|------|
| **协议** | WebSocket (ws://host:port/ws) |
| **心跳机制** | APP 每 5 秒发送心跳包，保持连接活跃 |
| **消息确认** | 双向消息确认机制，防止重复处理 |
| **加密支持** | 支持 AES 加密（可选）|
| **重连机制** | 断线自动重连，指数退避（5s → 10s → 20s...最大 10min）|
| **异步处理** | APP 发送消息后立即返回，不等待执行结果 |

---

## 2. WebSocket 连接机制

### 2.1 连接建立流程

```
APP                           后端
 |                             |
 |--- WebSocket 握手 --------->|
 |<-- 101 Switching Protocols -|
 |                             |
 |--- {"td": timestamp} ------>| 时间戳同步
 |                             |
 |<-- onOpen 回调 -------------|
 |                             |
 |--- 开始心跳循环（5s/次）---->|
 |                             |
```

### 2.2 心跳保活

**APP 发送心跳包**（每 5 秒）：

```json
{
  "type": 11
}
```

**心跳失败处理**：
1. 检测心跳发送失败
2. 关闭新消息接收（`enableLoopRunning = false`）
3. 进入重连流程
4. 重连成功后刷新连接时间

### 2.3 重连机制

```kotlin
// WorkTool APP 重连逻辑（WebSocketManager.java）
private static final int reconnectInt = 5000;  // 初始重连间隔 5 秒

fun reConnect() {
    connecting = true
    var interval = reconnectInt
    while (true) {
        if (connect()) {
            connecting = false
            break
        }
        Thread.sleep(interval)
        if (interval < 600000) {  // 最大间隔 10 分钟
            interval *= 2  // 指数退避
        }
    }
}
```

---

## 3. 数据包格式规范

### 3.1 外层包装：WeworkMessageListBean

**用途**：所有 WebSocket 消息的外层包装

```kotlin
class WeworkMessageListBean<T> {
    var socketType: Int           // 消息类型
    var messageId: String         // 消息 ID（时间戳 + UUID）
    var meta: String?             // 自定义元信息
    var apiSend: Int?             // 0=后台消息, 1=API 指令调用
    var list: ArrayList<T>        // 消息列表（明文）
    var encryptedList: String     // 加密消息列表
    var encryptType: Int          // 0=不加密, 1=AES
}
```

**socketType 类型**：

| 值 | 类型 | 说明 |
|----|------|------|
| 0  | SOCKET_TYPE_HEARTBEAT | 心跳检测 |
| 1  | SOCKET_TYPE_MESSAGE_CONFIRM | 消息确认（APP 确认收到后端指令）|
| 2  | SOCKET_TYPE_MESSAGE_LIST | 消息列表（主要业务数据）|
| 3  | SOCKET_TYPE_RAW_CONFIRM | 执行指令结果确认 |

**消息 ID 生成规则**：

```kotlin
// 格式：YYYY-MM-DD#HH:mm:ss#UUID
messageId = TimeUtils.date2String(Date()).replace(" ", "#") + "#" + UUID.randomUUID()
// 示例："2025-10-12#14:30:25#a1b2c3d4-e5f6-7890-1234-567890abcdef"
```

### 3.2 内层数据：WeworkMessageBean

**用途**：实际的业务消息内容

```java
class WeworkMessageBean {
    // ========== 元信息 ==========
    public String messageId;          // 消息 ID（从外层同步）
    public String meta;               // 自定义信息（从外层同步）
    public Integer apiSend;           // API 类型（从外层同步）
    public Integer type;              // 消息业务类型
    
    // ========== 房间信息 ==========
    public List<String> titleList;    // 群名列表（通常只有一个）
    public Integer roomType;          // 房间类型（1=外部群, 2=外部联系人, 3=内部群, 4=内部联系人）
    
    // ========== 消息内容 ==========
    public String receivedName;       // 接收人/发送人名称
    public String receivedContent;    // 消息内容（已移除 @me）
    public String originalContent;    // 原始消息内容
    public Integer textType;          // 消息类型（1=文本, 2=图片, 3=语音...）
    public List<SubMessageBean> messageList;  // 消息列表（屏幕可见的所有消息）
    
    // ========== 发送消息相关 ==========
    public String at;                 // 要 @ 的昵称
    public List<String> atList;       // 要 @ 的昵称列表
    
    // ========== 群操作相关 ==========
    public String groupName;          // 群名
    public String groupOwner;         // 群主名称
    public List<String> selectList;   // 成员名单
    public Integer groupNumber;       // 成员数
    public String groupAnnouncement;  // 群公告
    public String groupRemark;        // 群备注
    
    // ========== 其他 ==========
    public String log;                // 日志内容
}
```

### 3.3 子消息结构：SubMessageBean

**用途**：表示聊天界面中的单条消息

```java
class SubMessageBean {
    public Integer sender;              // 0=其他人, 1=机器人自己, 2=系统消息
    public Integer textType;            // 消息类型（同外层 textType）
    public List<ItemMessageBean> itemMessageList;  // 消息项列表
    public List<String> nameList;       // 发送人姓名列表
    public byte[] image;                // 图片数据（可选）
}
```

### 3.4 消息项结构：ItemMessageBean

**用途**：消息的具体文本内容

```java
class ItemMessageBean {
    public Integer feature;  // 0=消息头（时间/系统提示）, 2=消息内容
    public String text;      // 文本内容
}
```

---

## 4. APP → 后端：消息上报

### 4.1 上报消息列表

**业务场景**：APP 定时扫描企业微信聊天界面，将屏幕可见的所有消息发送给后端

**type 值**：`101` (`TYPE_RECEIVE_MESSAGE_LIST`)

**完整数据包示例**：

```json
{
  "socketType": 2,
  "messageId": "2025-10-12#14:30:25#a1b2c3d4-xxxx",
  "meta": null,
  "apiSend": 0,
  "encryptType": 0,
  "list": [
    {
      "type": 101,
      "messageId": "2025-10-12#14:30:25#a1b2c3d4-xxxx",
      "meta": null,
      "apiSend": 0,
      "titleList": ["测试群"],
      "roomType": 1,
      "messageList": [
        {
          "sender": 0,
          "textType": 1,
          "nameList": ["张三"],
          "itemMessageList": [
            {
              "feature": 0,
              "text": "14:30"
            },
            {
              "feature": 2,
              "text": "@机器人 早上好"
            }
          ]
        },
        {
          "sender": 1,
          "textType": 1,
          "nameList": ["机器人"],
          "itemMessageList": [
            {
              "feature": 2,
              "text": "你好！很高兴为你服务"
            }
          ]
        },
        {
          "sender": 0,
          "textType": 1,
          "nameList": ["李四"],
          "itemMessageList": [
            {
              "feature": 2,
              "text": "今天天气不错"
            }
          ]
        }
      ]
    }
  ]
}
```

**关键特性**：

1. **批量上报**：`messageList` 包含屏幕可见的 10-20 条消息（不区分新旧）
2. **无时间戳**：APP 不提供消息时间戳，只有 `feature=0` 的时间文本（如 "14:30"）
3. **无唯一 ID**：每条消息没有唯一标识，需要后端自行去重
4. **sender 标识**：
   - `0` = 群内其他人发送的消息
   - `1` = 机器人自己发送的消息
   - `2` = 系统消息（如"张三加入群聊"）

### 4.2 上报日志

**type 值**：
- `301` (`ROBOT_LOG`) - 普通日志
- `302` (`ROBOT_ERROR_LOG`) - 错误日志

**数据格式**：

```json
{
  "socketType": 2,
  "messageId": "2025-10-12#14:30:25#xxxx",
  "list": [
    {
      "type": 301,
      "log": "成功发送消息到群聊：测试群"
    }
  ]
}
```

### 4.3 消息确认（APP 确认收到后端指令）

**socketType 值**：`1` (`SOCKET_TYPE_MESSAGE_CONFIRM`)

**用途**：APP 收到后端指令后，立即发送确认包，防止重复执行

**数据格式**：

```json
{
  "socketType": 1,
  "messageId": "2025-10-12#14:30:25#xxxx"
}
```

**APP 确认逻辑**：

```kotlin
// WebSocketManager.java
fun confirm(messageId: String): Boolean {
    if (messageId == null || messageId.isEmpty()) return true
    
    // 发送确认包
    send(WeworkMessageListBean(messageId, SOCKET_TYPE_MESSAGE_CONFIRM))
    
    // 检查是否已处理过
    if (messageIdMap.containsKey(messageId)) return false  // 重复，跳过
    
    // 记录已处理（30 秒后自动清除）
    messageIdMap.put(messageId, currentTimeMillis + 30 * 1000)
    return true  // 继续处理
}
```

---

## 5. 后端 → APP：指令下发

### 5.1 发送消息指令

**业务场景**：后端指示 APP 在指定群聊发送消息

**type 值**：`203` (`SEND_MESSAGE`)

**数据包示例**：

```json
{
  "socketType": 2,
  "messageId": "backend-2025-10-12-001",
  "meta": "ai_reply",
  "apiSend": 1,
  "list": [
    {
      "type": 203,
      "messageId": "backend-2025-10-12-001",
      "meta": "ai_reply",
      "apiSend": 1,
      "titleList": ["测试群"],
      "receivedContent": "你好！我是 AI 助手，请问有什么可以帮你？",
      "at": "张三",
      "atList": null
    }
  ]
}
```

**字段说明**：

| 字段 | 必填 | 说明 |
|------|------|------|
| `type` | ✅ | 固定值 `203` |
| `titleList` | ✅ | 群名列表（通常只有一个元素）|
| `receivedContent` | ✅ | 要发送的消息内容 |
| `at` | ❌ | 要 @ 的单个昵称 |
| `atList` | ❌ | 要 @ 的多个昵称列表 |
| `meta` | ❌ | 自定义元信息（用于追踪）|

### 5.2 回复消息指令

**type 值**：`204` (`REPLY_MESSAGE`)

**用途**：引用回复特定消息

**数据包示例**：

```json
{
  "socketType": 2,
  "messageId": "backend-2025-10-12-002",
  "list": [
    {
      "type": 204,
      "titleList": ["测试群"],
      "receivedName": "张三",
      "originalContent": "早上好",
      "textType": 1,
      "receivedContent": "早上好！今天天气真不错"
    }
  ]
}
```

### 5.3 停止任务并返回首页

**type 值**：`201` (`STOP_AND_GO_HOME`)

**用途**：紧急停止所有任务

**数据包示例**：

```json
{
  "socketType": 2,
  "messageId": "backend-2025-10-12-003",
  "list": [
    {
      "type": 201
    }
  ]
}
```

### 5.4 消息撤回

**type 值**：`226` (`RECALL_MESSAGE`)

**数据包示例**：

```json
{
  "socketType": 2,
  "messageId": "backend-2025-10-12-004",
  "list": [
    {
      "type": 226,
      "titleList": ["测试群"],
      "receivedName": "机器人",
      "originalContent": "要撤回的消息内容",
      "textType": 1
    }
  ]
}
```

### 5.5 清空客户端指令队列

**type 值**：`304` (`ROBOT_QUEUE_CLEAR`)

**用途**：清空 APP 端未执行的指令队列

```json
{
  "socketType": 2,
  "messageId": "backend-2025-10-12-005",
  "list": [
    {
      "type": 304
    }
  ]
}
```

---

## 6. 完整交互流程

### 6.1 场景：用户 @ 机器人，AI 生成回复

```
┌────────────┐          ┌────────────┐          ┌────────────┐
│  企业微信   │          │ WorkTool   │          │  后端服务   │
│            │          │    APP     │          │ qywx_ai_bot│
└─────┬──────┘          └──────┬─────┘          └──────┬─────┘
      │                        │                       │
      │  用户发送："@机器人 你好" │                       │
      │───────────────────────>│                       │
      │                        │                       │
      │                        │ ① 扫描聊天界面         │
      │                        │    获取消息列表        │
      │                        │                       │
      │                        │ ② 上报消息列表         │
      │                        │   (type=101)          │
      │                        │──────────────────────>│
      │                        │                       │
      │                        │ ③ 发送确认             │
      │                        │<─────────────────────┤│
      │                        │                       │
      │                        │                       │ ④ 后端处理：
      │                        │                       │   - 创建 Task(NEW_MESSAGE)
      │                        │                       │   - MessageExecutor 去重
      │                        │                       │   - 识别 @机器人
      │                        │                       │   - 创建 Task(LLM_REQUEST)
      │                        │                       │   - LLMExecutor 调用 AI
      │                        │                       │   - 创建 Task(SEND_MESSAGE)
      │                        │                       │
      │                        │ ⑤ 下发发送指令         │
      │                        │   (type=203)          │
      │                        │<─────────────────────┤│
      │                        │                       │
      │                        │ ⑥ 确认收到指令         │
      │                        │   (socketType=1)      │
      │                        │──────────────────────>│
      │                        │                       │
      │                        │ ⑦ 执行发送消息         │
      │<───────────────────────│                       │
      │ 机器人回复："你好！"    │                       │
      │                        │                       │
      │                        │ ⑧ 上报新消息列表       │
      │                        │   (包含机器人回复)     │
      │                        │──────────────────────>│
      │                        │                       │
      │                        │                       │ ⑨ 后端去重：
      │                        │                       │   - 识别为机器人消息
      │                        │                       │   - 标记 is_bot_reply=True
      │                        │                       │   - 不触发新回复
```

### 6.2 关键时序

| 步骤 | 耗时 | 说明 |
|------|------|------|
| ① APP 扫描界面 | 1-3s | APP 定时轮询（配置间隔）|
| ② 上报消息 | <100ms | WebSocket 传输 |
| ③-④ 后端处理 | 2-5s | 包含 LLM 调用 |
| ⑤ 下发指令 | <100ms | WebSocket 传输 |
| ⑥-⑦ APP 执行 | 1-3s | 依赖企微 UI 操作 |
| **总计** | **4-11s** | 从用户发送到机器人回复 |

---

## 7. Handler 层实现指南

### 7.1 WebSocket Handler 架构

```python
# src/qywx_ai_bot/handlers/websocket_handler.py

import tornado.websocket
import json
from loguru import logger
from qywx_ai_bot.services.task_service import TaskService
from qywx_ai_bot.models.enums import TaskType, TaskStatus

class WebSocketHandler(tornado.websocket.WebSocketHandler):
    """WorkTool APP WebSocket 连接处理器"""
    
    # 存储所有活跃连接
    connections = set()
    
    def check_origin(self, origin):
        """允许跨域连接"""
        return True
    
    def open(self):
        """连接建立"""
        self.connections.add(self)
        logger.info(f"WebSocket 连接建立，当前连接数：{len(self.connections)}")
    
    def on_message(self, message):
        """接收消息"""
        try:
            # 解析消息
            data = json.loads(message)
            socket_type = data.get('socketType', 0)
            
            # 路由到不同处理器
            if socket_type == 0:
                self._handle_heartbeat(data)
            elif socket_type == 1:
                self._handle_message_confirm(data)
            elif socket_type == 2:
                self._handle_message_list(data)
            else:
                logger.warning(f"未知 socketType: {socket_type}")
                
        except json.JSONDecodeError as e:
            logger.error(f"JSON 解析失败: {e}, 原始消息: {message[:200]}")
        except Exception as e:
            logger.exception(f"消息处理失败: {e}")
    
    def on_close(self):
        """连接关闭"""
        self.connections.discard(self)
        logger.info(f"WebSocket 连接关闭，当前连接数：{len(self.connections)}")
    
    def _handle_heartbeat(self, data):
        """处理心跳包"""
        logger.debug("收到心跳包")
        # 心跳包无需响应
    
    def _handle_message_confirm(self, data):
        """处理消息确认"""
        message_id = data.get('messageId')
        logger.debug(f"收到消息确认: {message_id}")
        # TODO: 更新 Task 状态为已确认
    
    def _handle_message_list(self, data):
        """处理消息列表"""
        message_list = data.get('list', [])
        
        for msg in message_list:
            msg_type = msg.get('type')
            
            if msg_type == 101:  # TYPE_RECEIVE_MESSAGE_LIST
                self._handle_receive_message_list(msg, data)
            elif msg_type in [301, 302]:  # ROBOT_LOG
                self._handle_robot_log(msg)
            else:
                logger.debug(f"忽略消息类型: {msg_type}")
    
    def _handle_receive_message_list(self, msg, wrapper_data):
        """处理接收到的聊天消息列表"""
        group_name = msg.get('titleList', [''])[0]
        room_type = msg.get('roomType', 0)
        message_list = msg.get('messageList', [])
        
        logger.info(f"收到消息列表: 群名={group_name}, 消息数={len(message_list)}")
        
        # 创建 Task 交给 Executor 处理
        TaskService.create_task(
            task_type=TaskType.NEW_MESSAGE,
            params={
                'group_name': group_name,
                'room_type': room_type,
                'message_list': message_list,
                'wrapper_message_id': wrapper_data.get('messageId'),
            },
            status=TaskStatus.READY
        )
    
    def _handle_robot_log(self, msg):
        """处理机器人日志"""
        log_content = msg.get('log', '')
        logger.info(f"[APP LOG] {log_content}")
    
    @classmethod
    def send_command(cls, command: dict):
        """向所有连接的 APP 发送指令"""
        message = json.dumps(command, ensure_ascii=False)
        
        for conn in cls.connections:
            try:
                conn.write_message(message)
                logger.info(f"发送指令成功: {command.get('list', [{}])[0].get('type')}")
            except Exception as e:
                logger.error(f"发送指令失败: {e}")
```

### 7.2 发送消息工具类

```python
# src/qywx_ai_bot/utils/worktool_sender.py

import time
import uuid
from typing import Optional, List
from qywx_ai_bot.handlers.websocket_handler import WebSocketHandler

class WorkToolSender:
    """WorkTool 消息发送工具"""
    
    @staticmethod
    def _generate_message_id() -> str:
        """生成消息 ID"""
        timestamp = time.strftime("%Y-%m-%d#%H:%M:%S")
        return f"{timestamp}#{uuid.uuid4()}"
    
    @staticmethod
    def send_message(
        group_name: str,
        content: str,
        at: Optional[str] = None,
        at_list: Optional[List[str]] = None,
        meta: Optional[str] = None
    ):
        """发送消息到群聊"""
        message_id = WorkToolSender._generate_message_id()
        
        command = {
            "socketType": 2,
            "messageId": message_id,
            "meta": meta,
            "apiSend": 1,
            "encryptType": 0,
            "list": [{
                "type": 203,  # SEND_MESSAGE
                "messageId": message_id,
                "meta": meta,
                "apiSend": 1,
                "titleList": [group_name],
                "receivedContent": content,
                "at": at,
                "atList": at_list
            }]
        }
        
        WebSocketHandler.send_command(command)
        return message_id
    
    @staticmethod
    def recall_message(
        group_name: str,
        original_content: str,
        sender_name: str = "机器人",
        text_type: int = 1
    ):
        """撤回消息"""
        message_id = WorkToolSender._generate_message_id()
        
        command = {
            "socketType": 2,
            "messageId": message_id,
            "apiSend": 1,
            "list": [{
                "type": 226,  # RECALL_MESSAGE
                "messageId": message_id,
                "titleList": [group_name],
                "receivedName": sender_name,
                "originalContent": original_content,
                "textType": text_type
            }]
        }
        
        WebSocketHandler.send_command(command)
        return message_id
```

### 7.3 消息类型枚举

```python
# src/qywx_ai_bot/models/worktool_enums.py

from enum import IntEnum

class WorkToolMessageType(IntEnum):
    """WorkTool 消息类型"""
    # 心跳
    HEART_BEAT = 11
    
    # 消息上报
    TYPE_RECEIVE_MESSAGE_LIST = 101
    TYPE_CONSOLE_TOAST = 102
    
    # 控制指令
    STOP_AND_GO_HOME = 201
    LOOP_RECEIVE_NEW_MESSAGE = 202
    SEND_MESSAGE = 203
    REPLY_MESSAGE = 204
    RELAY_MESSAGE = 205
    INIT_GROUP = 206
    UPDATE_GROUP = 207
    RECALL_MESSAGE = 226
    
    # 日志
    ROBOT_LOG = 301
    ROBOT_ERROR_LOG = 302
    ROBOT_QUEUE_CLEAR = 304
```

---

## 8. 注意事项与最佳实践

### 8.1 消息去重至关重要

**问题**：APP 每次上报 10-20 条消息，包含新旧消息混合

**解决方案**：
1. 使用 MD5 指纹：`MD5(sender_name + "|" + content)`
2. Redis 缓存最近 100 条指纹
3. 数据库唯一索引：`(group_name, fingerprint)`

### 8.2 机器人消息识别

**问题**：机器人发送消息后，APP 会再次上报该消息

**解决方案**：
1. 识别 `sender=1` 的消息为机器人消息
2. 标记 `is_bot_reply=True`
3. 不触发新的 LLM 请求

### 8.3 @ 机器人检测

```python
def is_at_bot(content: str, bot_name: str = "机器人") -> bool:
    """检测是否 @ 了机器人"""
    return f"@{bot_name}" in content or f"@ {bot_name}" in content
```

### 8.4 异步处理

**重要**：Handler 必须立即返回，不能阻塞

```python
# ✅ 正确：创建 Task 后立即返回
def _handle_receive_message_list(self, msg, wrapper_data):
    TaskService.create_task(...)  # 异步处理
    # 立即返回，不等待执行

# ❌ 错误：在 Handler 中调用耗时操作
def _handle_receive_message_list(self, msg, wrapper_data):
    process_message(msg)  # 阻塞！
    llm_response = call_llm(msg)  # 阻塞！
```

### 8.5 连接管理

```python
# 获取当前在线 APP 数量
@classmethod
def get_online_count(cls):
    return len(cls.connections)

# 广播消息到所有 APP
@classmethod
def broadcast(cls, message):
    for conn in cls.connections:
        conn.write_message(message)
```

---

## 9. 测试数据示例

### 9.1 模拟 APP 发送消息列表

```bash
# 使用 wscat 测试
wscat -c ws://localhost:16600/ws

# 发送心跳
> {"socketType":0,"messageId":"test-001","list":[{"type":11}]}

# 发送消息列表
> {"socketType":2,"messageId":"2025-10-12#14:30:25#test-002","list":[{"type":101,"titleList":["测试群"],"roomType":1,"messageList":[{"sender":0,"textType":1,"nameList":["张三"],"itemMessageList":[{"feature":2,"text":"@机器人 你好"}]}]}]}
```

### 9.2 后端发送指令

```python
# Python 测试脚本
from qywx_ai_bot.utils.worktool_sender import WorkToolSender

# 发送消息
WorkToolSender.send_message(
    group_name="测试群",
    content="你好！我是 AI 助手",
    at="张三"
)

# 撤回消息
WorkToolSender.recall_message(
    group_name="测试群",
    original_content="要撤回的消息"
)
```

---

## 10. 故障排查

### 10.1 连接问题

**问题**：APP 无法连接到后端

**排查步骤**：
1. 检查后端 WebSocket 服务是否启动：`netstat -ano | findstr 16600`
2. 检查防火墙是否放行端口 16600
3. 检查 APP 配置的 WebSocket URL 是否正确
4. 查看后端日志：是否有连接请求

### 10.2 消息未处理

**问题**：APP 发送消息，后端无响应

**排查步骤**：
1. 检查 `on_message` 是否被调用
2. 检查 JSON 解析是否成功
3. 检查 `socketType` 路由逻辑
4. 检查 Task 是否创建成功
5. 检查 Executor 是否启动

### 10.3 指令未执行

**问题**：后端发送指令，APP 无反应

**排查步骤**：
1. 检查 WebSocket 连接是否存活
2. 检查 `send_command` 是否执行成功
3. 检查 JSON 格式是否正确
4. 检查 `type` 值是否正确
5. 查看 APP 日志

---

## 附录：完整类型定义

### A.1 消息类型 (type)

| 值 | 常量名 | 说明 | 方向 |
|----|--------|------|------|
| 11 | HEART_BEAT | 心跳包 | APP → 后端 |
| 101 | TYPE_RECEIVE_MESSAGE_LIST | 上报消息列表 | APP → 后端 |
| 102 | TYPE_CONSOLE_TOAST | 交互通知 | 双向 |
| 201 | STOP_AND_GO_HOME | 停止任务返回首页 | 后端 → APP |
| 202 | LOOP_RECEIVE_NEW_MESSAGE | 回到首页接收消息 | 后端 → APP |
| 203 | SEND_MESSAGE | 发送消息 | 后端 → APP |
| 204 | REPLY_MESSAGE | 回复消息 | 后端 → APP |
| 226 | RECALL_MESSAGE | 撤回消息 | 后端 → APP |
| 301 | ROBOT_LOG | 普通日志 | APP → 后端 |
| 302 | ROBOT_ERROR_LOG | 错误日志 | APP → 后端 |
| 304 | ROBOT_QUEUE_CLEAR | 清空队列 | 后端 → APP |

### A.2 房间类型 (roomType)

| 值 | 常量名 | 说明 |
|----|--------|------|
| 1 | ROOM_TYPE_EXTERNAL_GROUP | 外部群 |
| 2 | ROOM_TYPE_EXTERNAL_CONTACT | 外部联系人 |
| 3 | ROOM_TYPE_INTERNAL_GROUP | 内部群 |
| 4 | ROOM_TYPE_INTERNAL_CONTACT | 内部联系人 |

### A.3 文本类型 (textType)

| 值 | 常量名 | 说明 |
|----|--------|------|
| 1 | TEXT_TYPE_PLAIN | 纯文本 |
| 2 | TEXT_TYPE_IMAGE | 图片 |
| 3 | TEXT_TYPE_VOICE | 语音 |
| 4 | TEXT_TYPE_CARD | 名片 |
| 5 | TEXT_TYPE_VIDEO | 视频 |
| 6 | TEXT_TYPE_LOCATION | 定位 |
| 7 | TEXT_TYPE_MICROPROGRAM | 小程序 |
| 8 | TEXT_TYPE_LINK | 链接 |
| 9 | TEXT_TYPE_FILE | 文件 |
| 15 | TEXT_TYPE_REPLY | 引用回复 |

---

**文档版本**：v1.0  
**最后更新**：2025-10-12  
**相关文档**：
- [架构设计](ai_bot架构设计.md)
- [数据库设置](DATABASE_SETUP.md)

