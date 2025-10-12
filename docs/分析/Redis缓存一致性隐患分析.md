<!-- e7f5a4b2-9c3e-4d8f-a1e2-3f6d8c9e7a5b -->
# Redis 缓存一致性隐患分析

**文档类型**: 技术风险分析  
**风险等级**: ⚠️ 中等  
**状态**: 🔴 TODO - 待优化  
**创建日期**: 2025-10-13

---

## 问题概述

当前系统使用 **Redis + 数据库双层去重机制**：
- **第一层**：Redis ZSET 存储消息指纹（快速查询）
- **第二层**：数据库唯一约束（最终保障）

**核心隐患**：Redis 缓存失效后，可能导致已处理消息被重复处理。

---

## 隐患场景分析

### 场景 1：Redis 重启但应用未重启 🔴

```
1. 应用运行中
   - Redis 缓存有 100 条消息指纹
   - 数据库有历史消息记录

2. Redis 服务重启（维护/崩溃）
   - Redis 缓存全部丢失
   - 应用未感知，继续运行

3. 新消息到达
   - 尝试写入 Redis → 成功（但缓存为空）
   - 写入数据库 → 唯一约束冲突，返回 None
   - 判定为"重复消息"，跳过 ✅ 正常

4. 但如果是旧消息重发？
   - Redis 中找不到（缓存丢失）
   - 数据库中存在（唯一约束阻止）
   - 不会重复处理 ✅ 数据库保障
```

**结论**：数据库唯一约束能够防止重复写入，但会有**性能损失**（Redis 失效后，每条消息都要查数据库）。

---

### 场景 2：Redis 缓存部分丢失 🟡

```
1. Redis 执行 FLUSHDB（误操作）
   - 特定群的缓存被清空
   - 其他群正常

2. 该群收到新消息
   - Redis 查询 → 不存在（缓存为空）
   - 写入数据库 → 唯一约束阻止
   - 判定为重复消息 ✅ 正常
```

**结论**：数据库保障有效。

---

### 场景 3：启动顺序问题 🟢

```
# main.py 中的启动顺序
await init_redis_on_startup()  # 1. 先初始化 Redis
task_pool.start()              # 2. 再启动任务池
app.listen()                   # 3. 最后启动 WebSocket

✅ 启动顺序正确，不会有问题
```

**结论**：启动时无隐患。

---

### 场景 4：Redis 网络抖动 🟡

```
1. Redis 连接不稳定（网络抖动）
2. 部分消息写入 Redis 失败
3. 依赖数据库唯一约束去重

✅ 已有健康检查机制（MessageExecutor._check_redis_health）
✅ 写入失败时自动降级到仅数据库去重
```

**结论**：已有缓解措施。

---

## 当前缓解措施 ✅

### 1. 数据库唯一约束（最终保障）

```sql
-- chat_message 表
UNIQUE INDEX idx_robot_group_fingerprint (robot_id, group_name, fingerprint)
```

**作用**：即使 Redis 完全失效，数据库也能阻止重复写入。

### 2. Redis 健康检查（已实现）

**文件**: `src/qywx_ai_bot/executor/message_executor.py`

```python
def _check_redis_health(self, robot_id: str, group_name: str) -> bool:
    """检查 Redis 健康状态，缓存为空时自动重新初始化"""
    try:
        redis_client.ping()
        
        # 检查缓存是否存在
        cache_size = redis_client.zcard(redis_key)
        if cache_size == 0:
            logger.warning(f"Redis 缓存为空，尝试重新初始化")
            self._reinit_group_cache(robot_id, group_name)
        
        return True
    except Exception as e:
        logger.error(f"Redis 健康检查失败: {e}，降级到仅数据库去重")
        return False
```

**触发时机**：每次 MessageExecutor 处理消息前。

### 3. 降级策略

```python
# Redis 不可用时，跳过 Redis 写入
if redis_available:
    try:
        RedisService.add_message_fingerprint(...)
    except Exception as e:
        logger.warning(f"Redis 写入失败，降级到仅数据库去重")
```

---

## 🔴 TODO：待优化方案

### 优先级 P1：Redis 持久化（强烈建议）

**方案**：启用 Redis AOF 持久化

**配置**: `redis.conf`

```conf
# 启用 AOF 持久化
appendonly yes

# 每秒同步一次（平衡性能和安全性）
appendfsync everysec

# AOF 文件重写阈值
auto-aof-rewrite-percentage 100
auto-aof-rewrite-min-size 64mb
```

**优点**：
- ✅ Redis 重启后数据不丢失
- ✅ 无需修改应用代码
- ⚠️ 轻微性能损失（可接受）

**缺点**：
- 需要运维配置
- 磁盘空间占用

---

### 优先级 P2：监控告警

**方案**：添加 Redis 监控

```python
# 定期检查 Redis 连接状态
@periodic_task(interval=60)  # 每分钟检查一次
def monitor_redis_health():
    try:
        redis_client.ping()
        # 检查所有活跃群的缓存大小
        for robot_id, group_name in active_groups:
            cache_size = redis_client.zcard(f"worktool:messages:{robot_id}:{group_name}")
            if cache_size == 0:
                alert(f"Redis 缓存异常: {robot_id}/{group_name}")
    except Exception as e:
        alert(f"Redis 连接失败: {e}")
```

**优点**：
- ✅ 及时发现问题
- ✅ 可主动处理

---

### 优先级 P3：缓存预热增强

**方案**：定期从数据库同步到 Redis

```python
# 每小时同步一次（应对缓存漂移）
@periodic_task(interval=3600)
def sync_redis_cache():
    """从数据库同步消息指纹到 Redis"""
    groups = ChatMessageService.get_all_groups()
    for robot_id, group_name in groups:
        messages = ChatMessageService.get_recent_messages(...)
        RedisService.init_group_cache(...)
```

**优点**：
- ✅ 防止缓存长期不一致
- ⚠️ 有一定性能开销

---

## 风险评估

| 场景 | 发生概率 | 影响程度 | 当前缓解 | 风险等级 |
|------|---------|---------|---------|---------|
| Redis 重启 | 低 | 中（性能降低） | 健康检查 + DB 保障 | 🟡 中 |
| Redis 误删 | 极低 | 中 | 健康检查 + DB 保障 | 🟡 中 |
| 网络抖动 | 中 | 低 | 降级策略 | 🟢 低 |
| 缓存漂移 | 低 | 低 | 健康检查 | 🟢 低 |

**总体风险评估**：🟡 中等（可接受，但建议优化）

---

## 实施建议

### 立即实施（本周）
- ✅ Redis 健康检查（已完成）
- ✅ 降级策略（已完成）

### 短期实施（本月）
- 🔴 **启用 Redis AOF 持久化**（强烈建议）
- 🟡 添加 Redis 监控告警

### 长期规划（按需）
- 🟢 缓存预热增强
- 🟢 分布式 Redis 集群（高可用）

---

## 参考文档

- [Redis 持久化官方文档](https://redis.io/topics/persistence)
- [数据库设计文档](./DATABASE_SETUP.md)
- [架构设计文档](./ai_bot架构设计.md)

---

**更新记录**：
- 2025-10-13：创建文档，标记 Redis 持久化为 P1 优先级


