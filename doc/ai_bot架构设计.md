# 企业微信 AI Bot 架构设计

> **项目目标**：基于 WorkTool APP，构建企业微信群聊 AI 机器人后端  
> **参考架构**：Lone_Star（Task 驱动 + Executor 模式）  
> **创建日期**：2025-10-12

---

## 1. 核心架构：三层解耦

```
┌─────────────────────────────────────────┐
│  WebSocket 交互层（无状态）              │
│  - 接收 APP 消息 → 创建 Task             │
│  - 提供 API 供 Executor 调用发送消息     │
│  - 不处理业务逻辑                        │
└──────────────┬──────────────────────────┘
               │
               ▼
┌─────────────────────────────────────────┐
│  Task 层（解耦中介）                     │
│  - 数据库持久化任务                      │
│  - 状态机：Ready → Processing → Finished │
└──────────────┬──────────────────────────┘
               │
               ▼
┌─────────────────────────────────────────┐
│  Executor 层（业务执行）                 │
│  - MessageExecutor（处理新消息）         │
│  - LLMExecutor（调用 Agent 生成回复）    │
│  - SendExecutor（发送消息到 APP）        │
└─────────────────────────────────────────┘
         ↑
         └─── Main Loop 轮询调度
```

---

## 2. APP 消息结构（基于 WorkTool 真实代码）

### 消息层级结构

```
WeworkMessageListBean (WebSocket 包装)
 └─ list: [WeworkMessageBean]
     ├─ type: 101 (TYPE_RECEIVE_MESSAGE_LIST)
     ├─ titleList: ["群名"]        # 群聊标识
     ├─ roomType: 1/2/3/4          # 外部群/外部联系人/内部群/内部联系人
     └─ messageList: [SubMessageBean]  # 屏幕可见的所有消息（10-20条，不区分新旧）
         ├─ sender: 0/1/2          # 0=其他人, 1=机器人, 2=系统
         ├─ nameList: ["张三"]     # 发送人姓名
         └─ itemMessageList: [ItemMessageBean]
             ├─ feature: 0/2       # 0=消息头(时间), 2=消息内容
             └─ text: "早上好"     # 文本内容
```

**关键特性**：
- APP 每次发送屏幕可见的所有消息（不区分新旧）
- 没有消息唯一 ID 和时间戳
- 需要后端自行去重识别新消息

---

## 3. 消息去重方案：Redis 指纹缓存

### 消息指纹生成

```python
指纹 = MD5(发送人姓名 + "|" + 消息内容)
例如：MD5("张三|早上好") = "5d41402abc4b2a76b9719d911017c592"
```

### Redis 缓存设计

```
Key:   worktool:group:messages:{群名}
Type:  List
Value: [指纹1, 指纹2, ..., 指纹100]  (FIFO, 最多100条)

操作:
- LPUSH  新指纹插入头部
- LTRIM  0 99  保持100条
- LRANGE 0 -1  查找指纹是否存在
```

### 新消息识别流程

```
APP 发送 20条消息
  ↓
逐条提取 (nameList[0], itemMessage.text)
  ↓
计算指纹 → Redis 查找
  ├─ 存在 → 旧消息（跳过）
  └─ 不存在 → 新消息
       ├─ 写入 chat_message 表
       ├─ LPUSH 指纹到 Redis
       └─ 创建 LLM_REQUEST Task（如果 @机器人）
```

### 程序启动初始化

```sql
-- 加载每个群的最近 100 条消息指纹到 Redis
SELECT sender_name, content 
FROM chat_message 
WHERE group_name = '测试群' 
ORDER BY create_time DESC 
LIMIT 100
```

---

## 4. 完整数据流

```
APP 发消息（type=101, messageList）
  ↓
WebSocket Handler（解析消息）
  ├─ 创建 Task(type=NEW_MESSAGE, params={...})
  └─ 写入数据库
  ↓
Main Loop（每3秒扫描 Ready 任务）
  ↓
MessageExecutor.execute(task)
  ├─ 提取消息列表
  ├─ 过滤新消息（Redis 指纹去重）
  ├─ 写入 chat_message 表
  ├─ 检查是否 @机器人
  └─ 如果 @机器人 → 创建 Task(type=LLM_REQUEST)
  ↓
Main Loop（扫描到 LLM_REQUEST）
  ↓
LLMExecutor.execute(task)
  ├─ 调用 Agent 生成回复
  └─ 创建 Task(type=SEND_MESSAGE, params={reply})
  ↓
Main Loop（扫描到 SEND_MESSAGE）
  ↓
SendExecutor.execute(task)
  ├─ 调用 WebSocket API
  ├─ 构造 WeworkMessageBean(type=203)
  └─ WebSocket 发送到 APP → 发送消息
```

---

## 5. 核心表结构（初步设计）

### 5.1 Task 表（任务驱动核心）

```python
task (任务表)
├─ id               # 主键
├─ task_type        # NEW_MESSAGE | LLM_REQUEST | SEND_MESSAGE
├─ status           # Ready | Processing | Finished | Failed
├─ params           # JSON: 任务参数
├─ result           # JSON: 执行结果
├─ retry_count      # 重试次数
├─ priority         # 优先级（默认0）
├─ create_time
└─ update_time
```

### 5.2 ChatMessage 表（聊天记录持久化）

```python
chat_message (聊天记录表)
├─ id               # 主键
├─ group_name       # 群名（titleList[0]）
├─ room_type        # 1/2/3/4（外部群/外部联系人/内部群/内部联系人）
├─ sender_name      # 发送人姓名
├─ content          # 消息内容
├─ text_type        # 1=文本, 2=图片, 3=语音...
├─ fingerprint      # MD5(sender_name + "|" + content)（索引）
├─ is_bot_reply     # 是否机器人回复（0=用户, 1=机器人）
├─ create_time
└─ update_time

索引:
- idx_group_fingerprint (group_name, fingerprint) UNIQUE
- idx_group_time (group_name, create_time)
```

### 5.3 Group 表（可选，群聊元信息）

```python
group_info (群聊信息表)
├─ id
├─ group_name       # 群名（唯一）
├─ room_type        # 1/2/3/4
├─ member_count     # 成员数（可选）
├─ last_message_time # 最后消息时间
├─ status           # 1=活跃, 0=归档
├─ create_time
└─ update_time
```

---

## 6. 三种 Executor 实现

### 6.1 MessageExecutor（消息处理）

```python
class MessageExecutor(BaseExecutor):
    async def do_execute(self, task: Task) -> str:
        # 1. 解析任务参数
        params = task.params
        group_name = params['group_name']
        message_list = params['message_list']  # SubMessageBean[]
        
        # 2. 过滤新消息（Redis 指纹去重）
        new_messages = []
        for msg in message_list:
            if msg['sender'] != 0:  # 只处理其他人的消息
                continue
            
            sender_name = msg['nameList'][0]
            content = extract_content(msg['itemMessageList'])
            fingerprint = generate_fingerprint(sender_name, content)
            
            # Redis 查找
            if not redis_exists(group_name, fingerprint):
                new_messages.append({
                    'sender_name': sender_name,
                    'content': content,
                    'text_type': msg['textType']
                })
                # 标记已处理
                redis_mark_processed(group_name, fingerprint)
        
        # 3. 写入数据库
        for msg in new_messages:
            ChatMessageService.create(
                group_name=group_name,
                sender_name=msg['sender_name'],
                content=msg['content'],
                text_type=msg['text_type'],
                fingerprint=generate_fingerprint(msg['sender_name'], msg['content'])
            )
        
        # 4. 检查是否需要回复（@机器人）
        for msg in new_messages:
            if '@机器人' in msg['content']:
                # 创建 LLM 任务
                TaskService.create_task(
                    task_type=TaskType.LLM_REQUEST,
                    params={
                        'group_name': group_name,
                        'user_message': msg['content'],
                        'sender_name': msg['sender_name']
                    }
                )
        
        return f"处理 {len(new_messages)} 条新消息"
```

### 6.2 LLMExecutor（AI 回复生成）

```python
class LLMExecutor(BaseExecutor):
    async def do_execute(self, task: Task) -> str:
        # 1. 解析参数
        params = task.params
        group_name = params['group_name']
        user_message = params['user_message']
        
        # 2. 调用 Agent
        agent = ChatAgent()
        reply = await agent.generate_reply(
            group_name=group_name,
            user_message=user_message
        )
        
        # 3. 创建发送消息任务
        TaskService.create_task(
            task_type=TaskType.SEND_MESSAGE,
            params={
                'group_name': group_name,
                'content': reply
            }
        )
        
        return reply
```

### 6.3 SendExecutor（发送消息到 APP）

```python
class SendExecutor(BaseExecutor):
    async def do_execute(self, task: Task) -> str:
        # 1. 解析参数
        params = task.params
        group_name = params['group_name']
        content = params['content']
        
        # 2. 调用 WebSocket API
        await WebSocketManager.send_message(
            group_name=group_name,
            content=content
        )
        
        # 3. 记录机器人回复到数据库
        ChatMessageService.create(
            group_name=group_name,
            sender_name='机器人',
            content=content,
            is_bot_reply=True
        )
        
        return f"已发送消息到群聊: {group_name}"
```

---

## 7. 技术栈

### 后端框架
- **Python 3.10+**
- **Tornado** - WebSocket + HTTP 服务器
- **SQLAlchemy** - ORM
- **MySQL** - 数据库
- **Redis** - 消息指纹缓存
- **Alembic** - 数据库迁移

### LLM 集成
- **LangChain** - Agent 框架
- **OpenAI / Claude / Qwen** - LLM API
- **Langfuse** - Trace 追踪

### 工具库
- **Pydantic** - 数据验证
- **python-dotenv** - 配置管理
- **loguru** - 日志

---

## 8. 配置管理（.env）

```bash
# 数据库配置
QYWX_BOT_DB_HOST=localhost
QYWX_BOT_DB_PORT=3306
QYWX_BOT_DB_USER=root
QYWX_BOT_DB_PASSWORD=your_password
QYWX_BOT_DB_NAME=qywx_ai_bot

# Redis 配置
QYWX_BOT_REDIS_HOST=localhost
QYWX_BOT_REDIS_PORT=6379
QYWX_BOT_REDIS_DB=0

# LLM 配置
OPENAI_API_KEY=sk-xxx
ANTHROPIC_API_KEY=sk-ant-xxx

# Langfuse 配置
LANGFUSE_SECRET_KEY=sk-lf-xxx
LANGFUSE_PUBLIC_KEY=pk-lf-xxx
LANGFUSE_HOST=https://langfuse.example.com

# 调度器配置
WORKER_PROCESS_COUNT=1    # 进程数
WORKER_THREAD_COUNT=5     # 每进程线程数
POLLING_INTERVAL=3        # 轮询间隔（秒）

# WebSocket 配置
WEBSOCKET_PORT=16600
```

---

## 9. 目录结构（规划）

```
qywx_ai_bot/
├── src/qywx_ai_bot/
│   ├── models/                # ORM 模型
│   │   ├── task.py
│   │   ├── chat_message.py
│   │   └── enums.py
│   ├── handlers/              # WebSocket Handler
│   │   ├── base_handler.py
│   │   └── websocket_handler.py
│   ├── executor/              # 业务执行器
│   │   ├── base_executor.py
│   │   ├── executor_factory.py
│   │   ├── message_executor.py
│   │   ├── llm_executor.py
│   │   └── send_executor.py
│   ├── scheduler/             # 任务调度器
│   │   ├── task_executor.py
│   │   └── hybrid_pool_service.py
│   ├── services/              # 业务服务
│   │   ├── task_service.py
│   │   ├── chat_message_service.py
│   │   └── redis_service.py
│   ├── agent/                 # AI Agent
│   │   ├── base_agent.py
│   │   └── chat_agent.py
│   ├── resource/              # Prompt 模板
│   │   └── chat_prompt.jinja
│   ├── config.py              # 配置管理
│   ├── db.py                  # 数据库连接
│   └── main.py                # 应用入口
├── alembic/                   # 数据库迁移
├── tests/                     # 测试
├── .env
├── pyproject.toml
└── README.md
```

---

## 10. 核心设计原则

| 原则 | 说明 |
|------|------|
| **异步解耦** | Handler 立即返回，不等待执行 |
| **持久化** | Task 持久化到数据库，重启不丢失 |
| **无状态** | WebSocket 层不维护业务状态 |
| **可重试** | Executor 失败自动重试（默认3次） |
| **可追溯** | Langfuse Trace 记录完整调用链 |
| **链式调用** | Executor 通过创建新 Task 通信 |

---

## 11. 后续实现步骤

1. ✅ **架构设计** - 完成
2. ⏳ **数据库设计** - Task/ChatMessage/Group 表结构
3. ⏳ **WebSocket Handler** - 接收 APP 消息
4. ⏳ **MessageExecutor** - 消息去重 + 识别 @机器人
5. ⏳ **LLMExecutor** - Agent 生成回复
6. ⏳ **SendExecutor** - 发送消息到 APP
7. ⏳ **Main Loop** - 任务调度轮询
8. ⏳ **Redis 服务** - 指纹缓存
9. ⏳ **测试** - 端到端测试

---

**文档版本**：v1.0  
**最后更新**：2025-10-12

