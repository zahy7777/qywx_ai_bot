# 企业微信 AI Bot

基于 WorkTool APP 的企业微信群聊 AI 机器人后端服务

## 架构特点

- **Task 驱动**：异步解耦，任务持久化
- **Executor 模式**：可扩展的业务执行器
- **Redis 去重**：消息指纹缓存，识别新消息
- **Main Loop 调度**：多进程+多线程轮询

## 快速开始

### 1. 安装依赖

```bash
poetry install
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 填写配置
```

### 3. 数据库迁移

```bash
poetry run alembic upgrade head
```

### 4. 启动服务

```bash
poetry run qywx-bot
```

## 项目结构

详见 `doc/ai_bot架构设计.md`

## 开发文档

- [架构设计](doc/ai_bot架构设计.md)
- [Lone_Star 架构规范](doc/Lone_Star架构规范(仅供参考).md)

