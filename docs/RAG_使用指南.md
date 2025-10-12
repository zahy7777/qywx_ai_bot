# RAG (检索增强生成) 使用指南

## 📖 概述

本项目为企业微信AI Bot集成了RAG功能，使AI助手能够基于知识库（Wiki文档、测试用例）回答问题。

**核心能力**：
- ✅ 自动切分Wiki和测试用例文档
- ✅ 基于中文向量模型（text2vec-base-chinese）进行语义检索
- ✅ Level 1 纯向量检索（KNN）
- ✅ 与ChatAgent无缝集成
- ✅ 本地部署，数据安全可控

---

## 🏗️ 系统架构

```
┌─────────────┐
│ 用户提问    │
└──────┬──────┘
       │
       ↓
┌──────────────────────────────┐
│     ChatAgent (RAG增强)      │
│  1. 用户问题                 │
│  2. 知识检索 (KnowledgeRetriever) │
│  3. 构建Prompt (问题+知识)   │
│  4. LLM生成答案              │
└──────┬───────────────────────┘
       │
       ↓
┌──────────────────────────────┐
│   Elasticsearch (知识库)     │
│  - 向量索引 (768维)          │
│  - 292个知识chunks           │
│    - 9个Wiki chunks          │
│    - 283个Test Step chunks   │
└──────────────────────────────┘
```

---

## 🚀 快速开始

### 1. 环境准备

#### 启动 Elasticsearch

```bash
cd E:\DEV\ES\elasticsearch-8.12.2\bin
.\elasticsearch.bat
```

**验证连接**：
```bash
# 用户名: elastic
# 密码: M7luxeW=VpR60Bq0MY8V
curl -u elastic:密码 http://localhost:9200
```

#### 安装依赖

```bash
cd E:\PROJECT\Android\qywx_ai_bot
poetry install
```

---

### 2. 构建知识库

#### 步骤1: 切分Wiki文档（按 ## 标题）

```bash
poetry run python scripts/build_knowledge/1_chunk_wiki.py
```

**输出**: `wiki_chunks.json`

#### 步骤2: 切分测试用例（按 segment）

```bash
poetry run python scripts/build_knowledge/2_chunk_test_steps.py
```

**输出**: `test_step_chunks.json`

#### 步骤3: 向量化并导入ES

```bash
poetry run python scripts/build_knowledge/3_persist_to_es.py
```

**过程**：
1. 加载chunks
2. 下载并加载 embedding 模型（首次需下载约400MB）
3. 生成向量（768维）
4. 批量导入ES

**输出**: ES索引 `knowledge_base` (292个文档)

---

### 3. 测试RAG功能

```bash
poetry run python scripts/test_rag.py
```

**测试内容**：
- ✅ 知识检索器测试（3个查询）
- ✅ ChatAgent集成测试（3个对话）

---

## 📁 项目结构

```
qywx_ai_bot/
├── src/qywx_ai_bot/
│   ├── retriever/               # RAG检索模块
│   │   ├── models.py            # 知识chunk数据模型
│   │   ├── embedding_client.py  # Embedding客户端
│   │   └── knowledge_retriever.py  # 知识检索器 (Level 1 KNN)
│   │
│   ├── agent/
│   │   └── chat_agent.py        # ChatAgent (RAG增强版)
│   │
│   ├── executor/
│   │   └── llm_executor.py      # LLM执行器 (初始化retriever)
│   │
│   └── resource/
│       ├── chat_prompt.jinja    # Prompt模板 (增加知识库使用说明)
│       └── knowledge/           # 知识库原始文件
│           ├── wiki/            # Wiki Markdown文档
│           └── test_steps/      # 测试用例YAML文件
│
├── scripts/
│   ├── build_knowledge/         # 知识库构建脚本
│   │   ├── 1_chunk_wiki.py
│   │   ├── 2_chunk_test_steps.py
│   │   └── 3_persist_to_es.py
│   │
│   └── test_rag.py              # RAG功能测试脚本
│
├── .env                         # 环境配置 (ES连接、模型配置)
└── docs/
    └── RAG_使用指南.md          # 本文档
```

---

## ⚙️ 配置说明

### 环境变量 (`.env`)

```env
# Elasticsearch 配置
ELASTICSEARCH_HOSTS=localhost:9200
ELASTICSEARCH_USERNAME=elastic
ELASTICSEARCH_PASSWORD=M7luxeW=VpR60Bq0MY8V

# Embedding 模型配置
EMBEDDING_MODEL_NAME=shibing624/text2vec-base-chinese
```

### Prompt 模板更新

`chat_prompt.jinja` 中增加了知识库使用原则：

- **优先参考知识库**：如果提供了相关知识库内容，优先基于这些内容回答
- **引用来源**：回答时提及信息来源
- **准确性优先**：严格遵循知识库内容
- **承认未知**：没有相关信息时诚实告知

---

## 🔧 技术细节

### 1. 知识切分策略

| 数据源 | 切分规则 | 示例 |
|--------|---------|------|
| Wiki | 按 `##` 标题切分，保留 `#` 一级标题作为前缀 | `Readme > 环境准备` |
| Test Steps | 按 `segment` 字段切分，格式化为Markdown | `论文管理 - 提交环节` |

### 2. 向量化

- **模型**: `shibing624/text2vec-base-chinese`
- **维度**: 768
- **批量大小**: 32
- **相似度**: cosine

### 3. 检索策略

**Level 1 (当前实现)**: 纯向量检索 (KNN)
```python
retriever.search(query, top_k=3)
```

**Level 2 (TODO)**: 混合检索 (BM25 + KNN + RRF)

**Level 3 (TODO)**: 添加 Rerank

### 4. 数据流

```
用户消息 
  → KnowledgeRetriever.search() 
  → Elasticsearch KNN检索
  → 返回Top-K结果
  → _format_knowledge() 格式化
  → 注入Prompt
  → LLM生成回答
```

---

## 📊 性能指标

| 指标 | 数值 |
|------|------|
| 知识库大小 | 292 chunks |
| 向量维度 | 768 |
| 检索Top-K | 3 |
| 平均检索时间 | ~100ms |
| 首次模型加载 | ~5s |

---

## 🔍 常见问题

### Q1: ES连接失败？

**问题**: `ConnectionError: Connection refused`

**解决**:
```bash
# 检查ES是否启动
curl http://localhost:9200

# 如果未启动，运行
cd E:\DEV\ES\elasticsearch-8.12.2\bin
.\elasticsearch.bat
```

### Q2: 模型下载慢？

**问题**: `shibing624/text2vec-base-chinese` 下载慢

**解决**:
- 首次运行会自动下载到 `~/.cache/huggingface/`
- 约400MB，耐心等待
- 或手动下载：`huggingface-cli download shibing624/text2vec-base-chinese`

### Q3: 检索结果不准确？

**优化方向**:
1. 增加训练数据（更多Wiki和测试用例）
2. 升级到 Level 2（混合检索）
3. 添加 Rerank
4. 调整 `top_k` 参数

### Q4: 如何更新知识库？

**步骤**:
1. 添加新的Wiki或测试用例文件到 `src/qywx_ai_bot/resource/knowledge/`
2. 重新运行构建脚本：
   ```bash
   poetry run python scripts/build_knowledge/1_chunk_wiki.py
   poetry run python scripts/build_knowledge/2_chunk_test_steps.py
   poetry run python scripts/build_knowledge/3_persist_to_es.py
   ```
3. 重启Bot服务

---

## 🎯 后续优化方向

### 短期 (Level 2)
- [ ] 实现混合检索 (BM25 + KNN + RRF)
- [ ] 添加中文Rerank模型
- [ ] 优化chunk切分（语义切分）

### 中期 (Level 3)
- [ ] 增加更多数据源（API文档、用户手册）
- [ ] 实现增量更新
- [ ] 添加监控和日志

### 长期
- [ ] 多轮对话上下文管理
- [ ] 用户反馈收集和评估
- [ ] Fine-tune专用模型

---

## 📞 支持

如有问题，请：
1. 查看测试脚本输出日志
2. 检查 `logs/app.log`
3. 联系开发团队

---

**最后更新**: 2025-10-13

