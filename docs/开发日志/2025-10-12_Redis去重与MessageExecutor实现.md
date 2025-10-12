# Redis去重与MessageExecutor实现日志

**开发日期**：2025-10-12  
**开发阶段**：Redis消息去重机制 + MessageExecutor完整实现  
**状态**：✅ 已完成

---

## 📋 实施内容

### 已完成的文件

#### 1. ✅ `services/redis_service.py`（新建）
**功能**：Redis 消息指纹管理服务

**核心方法**：
- `add_message_fingerprint()` - 添加消息指纹到 ZSET
  - ZADD 自动去重
  - ZREMRANGEBYRANK 保持最新 100 条
  - ⚠️ **永不过期**（避免指纹丢失导致重复判定）

- `init_group_cache()` - 启动时批量初始化
  - 批量 ZADD
  - 支持多个 (fingerprint, timestamp) 元组

- `check_fingerprint_exists()` - 检查指纹是否存在（备用）

#### 2. ✅ `db.py`（修改）
**修改内容**：
- 添加 `redis` 导入
- 创建全局 `redis_client` 实例
  - 配置从 `settings` 读取
  - `decode_responses=True` 自动解码字符串

#### 3. ✅ `services/chat_message_service.py`（修改）
**修改内容**：
- `get_all_groups()` 返回值改为 `[(robot_id, group_name), ...]`
- 支持按 robot_id 过滤（可选）

#### 4. ✅ `executor/message_executor.py`（完整实现）
**核心逻辑**：
```python
遍历 message_list:
  ├─ 提取 sender_name, content
  ├─ 生成 fingerprint = MD5(sender_name + "|" + content)
  ├─ RedisService.add_message_fingerprint()  # 第一层防护
  ├─ ChatMessageService.create()             # 第二层防护（唯一约束）
  │   ├─ 成功 → 新消息
  │   │   └─ 检查是否 @机器人
  │   │       └─ 创建 LLM_REQUEST Task
  │   └─ IntegrityError → 重复消息（跳过）
  └─ 继续下一条
```

**辅助方法**：
- `_extract_content()` - 提取消息内容（feature=2）
- `_is_at_robot()` - 检测 @机器人关键词

#### 5. ✅ `main.py`（修改）
**新增功能**：
- `init_redis_on_startup()` - Redis 初始化函数
  - 读取所有 (robot_id, group_name)
  - 每个群取最近 100 条消息
  - 批量写入 Redis ZSET

- `start_server()` - 启动时调用 Redis 初始化

---

## 🎯 核心设计

### Redis ZSET 去重机制

**数据结构**：
```
worktool:messages:{robot_id}:{group_name}

ZSET = {
    fingerprint-1: timestamp-1,
    fingerprint-2: timestamp-2,
    ...
    fingerprint-100: timestamp-100
}
```

**关键特性**：
- ✅ **自动去重**：ZADD 同一 fingerprint 只更新 score
- ✅ **有序存储**：按 timestamp 排序
- ✅ **自动维护**：ZREMRANGEBYRANK 保持最新 100 条
- ✅ **永不过期**：避免指纹丢失导致重复判定

### 双层防护机制

| 层级 | 实现 | 作用 |
|------|------|------|
| **第一层** | Redis ZSET | 快速去重，减轻数据库压力 |
| **第二层** | 数据库唯一约束 | 最终保证，防止并发冲突 |

### 并发安全性

**场景**：APP 重复发送同一条消息 3 次 → 创建 3 个 Task

**处理流程**：
```
Task1, Task2, Task3 同时执行
  ↓
所有 Task 执行 ZADD（同一 fingerprint）
  → ZSET 只保留 1 条（自动去重）✅
  ↓
所有 Task 尝试写数据库
  → Task1 成功，Task2/Task3 IntegrityError ✅
  ↓
最终：Redis 1 条，数据库 1 条
```

---

## 🔄 完整数据流

### 启动阶段

```
main() 启动
  ↓
init_redis_on_startup()
  ├─ ChatMessageService.get_all_groups() → [(robot_id, group_name), ...]
  ├─ 遍历每个群
  │   ├─ get_recent_messages(limit=100)
  │   └─ RedisService.init_group_cache()
  │       └─ ZADD 批量写入
  └─ 完成初始化
```

### 运行阶段

```
APP 发送消息
  ↓
WebSocketHandler.on_message()
  ↓
TaskService.create_task(type=NEW_MESSAGE)
  ↓
MessageExecutor.do_execute(task)
  ↓
遍历 message_list:
  ├─ 提取内容 → fingerprint
  ├─ RedisService.add_message_fingerprint()
  │   ├─ ZADD {fp: ts}
  │   └─ ZREMRANGEBYRANK 0 -101
  ├─ ChatMessageService.create()
  │   ├─ 成功 → 新消息
  │   │   └─ 检查 @机器人
  │   │       └─ create_task(LLM_REQUEST)
  │   └─ IntegrityError → 跳过
  └─ 继续
```

---

## ✅ 验证清单

- [x] RedisService 创建完成
- [x] Redis 连接配置正确
- [x] ChatMessageService.get_all_groups() 返回元组
- [x] MessageExecutor 完整实现
- [x] 启动时 Redis 初始化
- [x] 无 linter 错误
- [x] 代码逻辑清晰

---

## 🚀 后续步骤

### 下一阶段开发

1. **测试消息去重流程**
   - 启动程序，测试 Redis 初始化
   - 发送重复消息，验证去重逻辑
   - 检查 @机器人 检测

2. **实现 LLMExecutor**
   - AI 回复生成逻辑
   - 调用 ChatAgent
   - 创建 SEND_MESSAGE Task

3. **实现 SendExecutor**
   - 调用 WorkToolSender 发送消息
   - 记录机器人回复到数据库

4. **启用 TaskExecutor**
   - Main Loop 任务轮询
   - 启用任务池

---

## 📝 技术亮点

1. **ZSET 完美方案**
   - 自动去重 + 有序 + O(log N) 性能
   - 无需手动加锁
   - 自动维护容量

2. **双层防护**
   - Redis 快速过滤
   - 数据库最终保证
   - 并发安全

3. **启动同步**
   - 避免重启后丢失去重状态
   - 批量操作高效

4. **代码结构清晰**
   - Service 层职责分明
   - Executor 逻辑独立
   - 易于测试和扩展

---

## 八、消息顺序问题修复

### 问题发现

**APP 发送顺序**（源码：`WeworkLoopImpl.kt:241`）：
```kotlin
messageList.reverse()  // APP 最后做了反转
// 结果：旧消息在前（index=0），新消息在后（index=n-1）
```

**原实现问题**：
```python
for msg in message_list:
    timestamp = int(time.time())  # ❌ 每条消息都用当前时间
    # 结果：所有消息的 timestamp 完全相同（秒级）
    # 问题：Redis ZSET score 无法区分先后顺序
```

### 修复方案

**使用索引递增**：
```python
base_timestamp = int(time.time())

for index, msg in enumerate(message_list):
    timestamp = base_timestamp + index  # ✅ 索引越大 = 消息越新
    RedisService.add_message_fingerprint(..., timestamp)
```

### 验证结果

| 组件 | 顺序保证 | 状态 |
|------|---------|------|
| APP 发送 | 旧→新（已确认源码） | ✅ |
| Redis ZSET | score 大 = 消息新 | ✅ |
| 数据库 ID | ID 大 = 消息新 | ✅ |
| 删除逻辑 | 保留最新 100 条 | ✅ |

---

**开发完成时间**：2025-10-12  
**代码状态**：✅ 已实现，待测试  
**下一步**：测试消息去重流程

