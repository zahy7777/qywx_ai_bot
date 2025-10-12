# 数据库设置指南

## 1. 数据库表结构

本项目包含两张核心表：

### 1.1 task 表（任务驱动核心）

任务表用于持久化所有异步任务，是整个系统的驱动核心。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 主键，自增 |
| task_type | INT | 任务类型（1=NEW_MESSAGE, 2=LLM_REQUEST, 3=SEND_MESSAGE） |
| status | INT | 任务状态（0=Ready, 1=Processing, 2=Finished, 3=Failed） |
| params | JSON | 任务参数（JSON 格式） |
| result | LONGTEXT | 执行结果 |
| retry_count | INT | 重试次数 |
| priority | INT | 优先级（数值越大优先级越高） |
| create_time | TIMESTAMP | 创建时间 |
| update_time | TIMESTAMP | 更新时间 |

**索引：**
- PRIMARY KEY (id)
- INDEX (task_type)
- INDEX (status)

### 1.2 chat_message 表（聊天记录持久化）

聊天记录表用于存储所有群聊消息，支持消息去重和历史查询。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INT | 主键，自增 |
| group_name | VARCHAR(255) | 群名 |
| room_type | INT | 房间类型（1=外部群, 2=外部联系人, 3=内部群, 4=内部联系人） |
| sender_name | VARCHAR(255) | 发送人姓名 |
| content | TEXT | 消息内容 |
| text_type | INT | 消息类型（1=文本, 2=图片, 3=语音...） |
| fingerprint | VARCHAR(64) | 消息指纹 MD5(sender_name + "\|" + content) |
| is_bot_reply | BOOLEAN | 是否机器人回复（0=用户消息, 1=机器人回复） |
| create_time | TIMESTAMP | 创建时间 |
| update_time | TIMESTAMP | 更新时间 |

**索引：**
- PRIMARY KEY (id)
- UNIQUE INDEX idx_group_fingerprint (group_name, fingerprint) - 防止消息重复
- INDEX idx_group_time (group_name, create_time) - 查询群聊历史
- INDEX (fingerprint) - 快速指纹查找

---

## 2. 数据库创建步骤

### 2.1 配置环境变量

复制 `.env.example` 为 `.env` 并配置数据库连接信息：

```bash
# 数据库配置
QYWX_BOT_DB_HOST=localhost
QYWX_BOT_DB_PORT=3306
QYWX_BOT_DB_USER=root
QYWX_BOT_DB_PASSWORD=your_password
QYWX_BOT_DB_NAME=qywx_ai_bot
```

### 2.2 创建数据库

**方法一：使用命令行**

```bash
mysql -h localhost -u root -p -e "CREATE DATABASE IF NOT EXISTS qywx_ai_bot DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
```

**方法二：使用 MySQL 客户端**

```sql
CREATE DATABASE IF NOT EXISTS qywx_ai_bot 
DEFAULT CHARACTER SET utf8mb4 
COLLATE utf8mb4_unicode_ci;
```

### 2.3 执行数据库迁移

使用 Alembic 创建表结构：

```bash
# 确保在项目根目录
cd E:\PROJECT\Android\qywx_ai_bot

# 安装依赖（如果未安装）
poetry install

# 执行迁移（创建表）
poetry run alembic upgrade head
```

### 2.4 验证表创建

```bash
# 查看所有表
mysql -h localhost -u root -p qywx_ai_bot -e "SHOW TABLES;"

# 查看 task 表结构
mysql -h localhost -u root -p qywx_ai_bot -e "DESCRIBE task;"

# 查看 chat_message 表结构
mysql -h localhost -u root -p qywx_ai_bot -e "DESCRIBE chat_message;"

# 查看索引
mysql -h localhost -u root -p qywx_ai_bot -e "SHOW INDEX FROM chat_message;"
```

---

## 3. Alembic 迁移管理

### 3.1 常用命令

```bash
# 查看当前迁移版本
poetry run alembic current

# 查看迁移历史
poetry run alembic history

# 升级到最新版本
poetry run alembic upgrade head

# 回滚一个版本
poetry run alembic downgrade -1

# 回滚到指定版本
poetry run alembic downgrade <revision_id>

# 生成新的迁移脚本（自动检测模型变化）
poetry run alembic revision --autogenerate -m "description"

# 手动创建空白迁移脚本
poetry run alembic revision -m "description"
```

### 3.2 迁移文件位置

迁移脚本存放在：`alembic/versions/`

当前迁移版本：
- `f257e79f08b0_initial_tables_task_and_chat_message.py` - 初始表创建

---

## 4. 模型文件说明

### 4.1 数据模型定义

```
src/qywx_ai_bot/models/
├── __init__.py          # 模型导出
├── enums.py             # 枚举类型定义
├── task.py              # Task 模型
└── chat_message.py      # ChatMessage 模型
```

### 4.2 枚举类型

**TaskType（任务类型）**
```python
class TaskType(IntEnum):
    NEW_MESSAGE = 1      # 新消息处理
    LLM_REQUEST = 2      # LLM 请求
    SEND_MESSAGE = 3     # 发送消息
```

**TaskStatus（任务状态）**
```python
class TaskStatus(IntEnum):
    READY = 0           # 就绪
    PROCESSING = 1      # 执行中
    FINISHED = 2        # 完成
    FAILED = 3          # 失败
```

**RoomType（房间类型）**
```python
class RoomType(IntEnum):
    EXTERNAL_GROUP = 1      # 外部群
    EXTERNAL_CONTACT = 2    # 外部联系人
    INTERNAL_GROUP = 3      # 内部群
    INTERNAL_CONTACT = 4    # 内部联系人
```

**TextType（消息类型）**
```python
class TextType(IntEnum):
    PLAIN = 1       # 文本
    IMAGE = 2       # 图片
    VOICE = 3       # 语音
    CARD = 4        # 名片
    VIDEO = 5       # 视频
    LOCATION = 6    # 定位
    MICROPROGRAM = 7  # 小程序
    LINK = 8        # 链接
    FILE = 9        # 文件
```

---

## 5. 消息去重机制

### 5.1 指纹生成

```python
import hashlib

def generate_fingerprint(sender_name: str, content: str) -> str:
    """生成消息指纹"""
    raw = f"{sender_name}|{content}"
    return hashlib.md5(raw.encode('utf-8')).hexdigest()
```

### 5.2 Redis 缓存结构

```
Key:   worktool:group:messages:{群名}
Type:  List
Value: [指纹1, 指纹2, ..., 指纹100]  (FIFO, 最多100条)
```

### 5.3 去重流程

1. APP 发送消息列表
2. 逐条计算消息指纹
3. 查询 Redis 缓存
4. 如果不存在：
   - 写入 `chat_message` 表
   - 添加指纹到 Redis
   - 创建后续任务（如需要）
5. 如果存在：跳过

---

## 6. 数据库优化建议

### 6.1 定期清理

```sql
-- 清理 30 天前的已完成任务
DELETE FROM task 
WHERE status = 2 
AND create_time < DATE_SUB(NOW(), INTERVAL 30 DAY);

-- 清理 90 天前的聊天记录（保留重要群聊）
DELETE FROM chat_message 
WHERE create_time < DATE_SUB(NOW(), INTERVAL 90 DAY)
AND group_name NOT IN ('重要群1', '重要群2');
```

### 6.2 索引优化

```sql
-- 如果查询慢，可以分析索引使用情况
EXPLAIN SELECT * FROM chat_message 
WHERE group_name = '测试群' 
ORDER BY create_time DESC 
LIMIT 100;

-- 查看索引统计
SHOW INDEX FROM chat_message;
```

### 6.3 监控查询

```sql
-- 查看慢查询
SHOW VARIABLES LIKE 'slow_query%';

-- 开启慢查询日志
SET GLOBAL slow_query_log = 'ON';
SET GLOBAL long_query_time = 1;  -- 1秒以上的查询
```

---

## 7. 故障排查

### 7.1 迁移失败

**问题：`Unknown database 'qywx_ai_bot'`**

解决：先创建数据库
```bash
mysql -h localhost -u root -p -e "CREATE DATABASE qywx_ai_bot;"
```

**问题：`Access denied for user 'root'@'localhost'`**

解决：检查 `.env` 文件中的数据库密码是否正确

### 7.2 连接失败

**问题：`Can't connect to MySQL server`**

解决：
1. 确认 MySQL 服务正在运行
2. 检查防火墙设置
3. 确认端口号正确（默认 3306）

### 7.3 字符编码问题

**问题：中文乱码**

解决：确保数据库字符集为 utf8mb4
```sql
ALTER DATABASE qywx_ai_bot CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

---

## 8. 快速启动检查清单

- [ ] MySQL 服务已启动
- [ ] 创建了 `qywx_ai_bot` 数据库
- [ ] 配置了 `.env` 文件
- [ ] 执行了 `poetry install`
- [ ] 执行了 `poetry run alembic upgrade head`
- [ ] 验证了表创建成功（`SHOW TABLES`）
- [ ] Redis 服务已启动（用于消息去重）

---

**文档版本**：v1.0  
**最后更新**：2025-10-12  
**相关文档**：[架构设计](../doc/ai_bot架构设计.md)

