# 企业微信客服机器人 RAG 系统实施计划

## 技术选型（已确定）

✅ **Embedding模型**: `shibing624/text2vec-base-chinese` (方案A)

✅ **检索策略**: Level 1 纯向量检索 (KNN)

✅ **Chunk粒度**:

  - Wiki: 按 `##` 标题切分
  - Test Steps: 按 `segment` 切分

✅ **知识库范围**: 全量导入

✅ **性能要求**: 不考虑性能优化

---

## 整体架构

```
用户消息(@机器人)
  ↓
ChatAgent (增强版)
  ├─→ KnowledgeRetriever → Elasticsearch (KNN检索)
  └─→ LLM (Claude)
  ↓
生成回复
```

---

## 实施步骤

### Phase 1: 环境准备

**Step 1.1: 启动 Elasticsearch**

```bash
# 使用 Docker 启动 ES 8.x
docker run -d \
  --name elasticsearch \
  -p 9200:9200 \
  -e "discovery.type=single-node" \
  -e "xpack.security.enabled=false" \
  docker.elastic.co/elasticsearch/elasticsearch:8.15.0
```

**Step 1.2: 安装 Python 依赖**

```bash
# 在 qywx_ai_bot 项目中添加依赖
poetry add sentence-transformers elasticsearch
# 或
pip install sentence-transformers elasticsearch
```

**Step 1.3: 下载 Embedding 模型**

```python
# 首次运行会自动下载
from sentence_transformers import SentenceTransformer
model = SentenceTransformer('shibing624/text2vec-base-chinese')
```

**Step 1.4: 配置文件**

```bash
# qywx_ai_bot/.env 添加
ELASTICSEARCH_HOSTS=localhost:9200
EMBEDDING_MODEL_NAME=shibing624/text2vec-base-chinese
```

---

### Phase 2: 知识库构建

**目录结构**

```
qywx_ai_bot/
├── scripts/
│   └── build_knowledge/
│       ├── __init__.py
│       ├── 1_chunk_wiki.py          # Wiki切分
│       ├── 2_chunk_test_steps.py    # Test Steps切分
│       └── 3_persist_to_es.py       # 向量化并导入ES
├── retriever/
│   ├── __init__.py
│   ├── models.py                     # Chunk数据模型
│   ├── embedding_client.py           # Embedding封装
│   └── knowledge_retriever.py        # 检索器
```

**Step 2.1: 创建数据模型**

文件: `qywx_ai_bot/retriever/models.py`

```python
from pydantic import BaseModel, Field
from typing import List, Optional
import uuid

class KnowledgeChunk(BaseModel):
    chunk_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    source_type: str = Field(..., description="wiki or test_step")
    source_file: str = Field(..., description="源文件相对路径")
    title: str = Field(..., description="标题")
    content: str = Field(..., description="内容")
    embedding: Optional[List[float]] = Field(None, description="768维向量")
    
    def to_es_doc(self):
        """转换为ES文档格式"""
        return {
            "_id": self.chunk_id,
            "_source": {
                "source_type": self.source_type,
                "source_file": self.source_file,
                "title": self.title,
                "content": self.content,
                "embedding": self.embedding
            }
        }
```

**Step 2.2: Wiki 切分脚本**

文件: `scripts/build_knowledge/1_chunk_wiki.py`

```python
import os
from pathlib import Path
import json

def chunk_wiki_by_h2(md_file):
    """按 ## 标题切分Wiki"""
    chunks = []
    with open(md_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    current_title = None
    current_content = []
    h1_title = None  # 保存一级标题作为前缀
    
    for line in lines:
        # 一级标题
        if line.startswith('# ') and not line.startswith('## '):
            h1_title = line.strip('# ').strip()
        # 二级标题
        elif line.startswith('## '):
            # 保存上一个chunk
            if current_title and current_content:
                full_title = f"{h1_title} > {current_title}" if h1_title else current_title
                chunks.append({
                    "source_type": "wiki",
                    "source_file": str(md_file),
                    "title": full_title,
                    "content": ''.join(current_content).strip()
                })
            
            # 开始新chunk
            current_title = line.strip('# ').strip()
            current_content = []
        else:
            if current_title:  # 只收集二级标题下的内容
                current_content.append(line)
    
    # 保存最后一个chunk
    if current_title and current_content:
        full_title = f"{h1_title} > {current_title}" if h1_title else current_title
        chunks.append({
            "source_type": "wiki",
            "source_file": str(md_file),
            "title": full_title,
            "content": ''.join(current_content).strip()
        })
    
    return chunks

def main():
    wiki_dir = Path("src/qywx_ai_bot/resource/knowledge/wiki")
    all_chunks = []
    
    for md_file in wiki_dir.glob("*.md"):
        print(f"处理: {md_file}")
        chunks = chunk_wiki_by_h2(md_file)
        all_chunks.extend(chunks)
        print(f"  生成 {len(chunks)} 个chunks")
    
    # 保存到JSON
    output_file = "wiki_chunks.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(all_chunks, f, ensure_ascii=False, indent=2)
    
    print(f"\n总计: {len(all_chunks)} 个chunks")
    print(f"已保存到: {output_file}")

if __name__ == "__main__":
    main()
```

**Step 2.3: Test Steps 切分脚本**

文件: `scripts/build_knowledge/2_chunk_test_steps.py`

```python
import os
from pathlib import Path
import json
import yaml

def chunk_test_steps_by_segment(yaml_file):
    """按 segment 切分测试用例"""
    with open(yaml_file, 'r', encoding='utf-8') as f:
        data = yaml.safe_load(f)
    
    chunks = []
    test_plan = data.get('test_plan', '')
    
    for segment in data.get('segments', []):
        # 构建内容
        content = f"# 测试场景: {segment['segment']}\n\n"
        
        if segment.get('description'):
            content += f"## 描述\n{segment['description']}\n\n"
        
        content += "## 测试步骤\n\n"
        for i, step in enumerate(segment.get('steps', []), 1):
            content += f"### 步骤 {i}\n"
            content += f"**操作**: {step.get('action', '')}\n\n"
            content += f"**预期结果**: {step.get('result', '')}\n\n"
            if step.get('test_data'):
                content += f"**测试数据**: {step.get('test_data')}\n\n"
        
        # 创建chunk
        rel_path = yaml_file.relative_to(Path.cwd())
        chunks.append({
            "source_type": "test_step",
            "source_file": str(rel_path),
            "title": f"{rel_path.stem} - {segment['segment']}",
            "content": content.strip()
        })
    
    return chunks

def main():
    test_steps_dir = Path("src/qywx_ai_bot/resource/knowledge/test_steps")
    all_chunks = []
    
    for yaml_file in test_steps_dir.rglob("*.yaml"):
        print(f"处理: {yaml_file}")
        try:
            chunks = chunk_test_steps_by_segment(yaml_file)
            all_chunks.extend(chunks)
            print(f"  生成 {len(chunks)} 个chunks")
        except Exception as e:
            print(f"  错误: {e}")
    
    # 保存到JSON
    output_file = "test_step_chunks.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(all_chunks, f, ensure_ascii=False, indent=2)
    
    print(f"\n总计: {len(all_chunks)} 个chunks")
    print(f"已保存到: {output_file}")

if __name__ == "__main__":
    main()
```

**Step 2.4: 向量化并导入ES**

文件: `scripts/build_knowledge/3_persist_to_es.py`

```python
import json
from sentence_transformers import SentenceTransformer
from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk
import sys

def create_index_if_not_exists(es, index_name):
    """创建索引（如果不存在）"""
    if not es.indices.exists(index=index_name):
        mapping = {
            "mappings": {
                "properties": {
                    "source_type": {"type": "keyword"},
                    "source_file": {"type": "keyword"},
                    "title": {"type": "text"},
                    "content": {"type": "text"},
                    "embedding": {
                        "type": "dense_vector",
                        "dims": 768,
                        "index": True,
                        "similarity": "cosine"
                    }
                }
            }
        }
        es.indices.create(index=index_name, body=mapping)
        print(f"索引 {index_name} 创建成功")

def main():
    # 1. 加载chunks
    wiki_chunks = json.load(open("wiki_chunks.json", encoding='utf-8'))
    test_step_chunks = json.load(open("test_step_chunks.json", encoding='utf-8'))
    all_chunks = wiki_chunks + test_step_chunks
    
    print(f"总计 {len(all_chunks)} 个chunks")
    
    # 2. 加载embedding模型
    print("加载Embedding模型...")
    model = SentenceTransformer('shibing624/text2vec-base-chinese')
    
    # 3. 批量生成embedding
    print("生成embeddings...")
    contents = [chunk['content'] for chunk in all_chunks]
    embeddings = model.encode(contents, show_progress_bar=True)
    
    # 添加embedding到chunks
    for chunk, embedding in zip(all_chunks, embeddings):
        chunk['embedding'] = embedding.tolist()
    
    # 4. 连接ES
    print("连接Elasticsearch...")
    es = Elasticsearch(['http://localhost:9200'])
    
    # 5. 创建索引
    index_name = "knowledge_base"
    create_index_if_not_exists(es, index_name)
    
    # 6. 批量导入
    print("导入到Elasticsearch...")
    actions = [
        {
            "_index": index_name,
            "_id": f"{chunk['source_type']}_{i}",
            "_source": chunk
        }
        for i, chunk in enumerate(all_chunks)
    ]
    
    success, failed = bulk(es, actions)
    print(f"成功导入: {success} 个")
    if failed:
        print(f"失败: {len(failed)} 个")
    
    # 7. 刷新索引
    es.indices.refresh(index=index_name)
    print("完成！")

if __name__ == "__main__":
    main()
```

---

### Phase 3: 检索器实现

**Step 3.1: Embedding客户端**

文件: `qywx_ai_bot/retriever/embedding_client.py`

```python
from sentence_transformers import SentenceTransformer
from typing import List

class EmbeddingClient:
    def __init__(self, model_name: str = 'shibing624/text2vec-base-chinese'):
        self.model = SentenceTransformer(model_name)
    
    def encode(self, texts: List[str]) -> List[List[float]]:
        """文本向量化"""
        embeddings = self.model.encode(texts)
        return [emb.tolist() for emb in embeddings]
    
    def encode_single(self, text: str) -> List[float]:
        """单个文本向量化"""
        return self.encode([text])[0]
```

**Step 3.2: 知识检索器**

文件: `qywx_ai_bot/retriever/knowledge_retriever.py`

```python
from elasticsearch import AsyncElasticsearch
from typing import List, Dict
from qywx_ai_bot.retriever.embedding_client import EmbeddingClient

class KnowledgeRetriever:
    def __init__(self, es_hosts: str = "localhost:9200", 
                 model_name: str = 'shibing624/text2vec-base-chinese'):
        self.es = AsyncElasticsearch([f"http://{es_hosts}"])
        self.embedding_client = EmbeddingClient(model_name)
        self.index_name = "knowledge_base"
    
    async def search(self, query: str, top_k: int = 3) -> List[Dict]:
        """
        纯向量检索 (Level 1)
        
        TODO: Level 2 - 混合检索 (BM25 + KNN)
        TODO: Level 3 - 添加 Rerank
        """
        # 1. 生成query向量
        query_vector = self.embedding_client.encode_single(query)
        
        # 2. KNN检索
        response = await self.es.search(
            index=self.index_name,
            body={
                "knn": {
                    "field": "embedding",
                    "query_vector": query_vector,
                    "k": top_k,
                    "num_candidates": top_k * 5
                },
                "_source": ["title", "content", "source_type", "source_file"]
            }
        )
        
        # 3. 格式化结果
        results = []
        for hit in response['hits']['hits']:
            results.append({
                "title": hit['_source']['title'],
                "content": hit['_source']['content'],
                "source_type": hit['_source']['source_type'],
                "source_file": hit['_source']['source_file'],
                "score": hit['_score']
            })
        
        return results
    
    async def close(self):
        """关闭ES连接"""
        await self.es.close()
```

---

### Phase 4: Agent集成

**Step 4.1: 修改ChatAgent**

文件: `qywx_ai_bot/agent/chat_agent.py`

```python
"""聊天 Agent 实现（RAG增强版）"""
from typing import Optional
from pydantic import Field

from qywx_ai_bot.agent.base_agent import BaseAgent, BaseAgentInput, BaseAgentOutput, HR
from qywx_ai_bot.llm.client import ANTHROPIC_CLIENT
from qywx_ai_bot.retriever.knowledge_retriever import KnowledgeRetriever

class ChatAgentInput(BaseAgentInput):
    """聊天 Agent 输入"""
    group_name: str = Field(description="群名")
    user_message: str = Field(description="用户消息内容")
    sender_name: str = Field(description="发送人姓名")

class ChatAgentOutput(BaseAgentOutput):
    """聊天 Agent 输出"""
    reply: str = Field(default="", description="AI 回复内容")

class ChatAgent(BaseAgent):
    """聊天 Agent (RAG增强)"""
    
    def __init__(self, retriever: Optional[KnowledgeRetriever] = None):
        super().__init__(
            template_name="chat_prompt.jinja",
            llm=ANTHROPIC_CLIENT,
            model="claude-3-5-sonnet-20241022",
            has_sys_role=True,
            temperature=0.7,
            max_tokens=2000
        )
        self.retriever = retriever
    
    async def async_process(self, user_input: ChatAgentInput) -> ChatAgentOutput:
        """异步处理（带RAG）"""
        # 1. 检索相关知识
        knowledge_context = ""
        if self.retriever:
            try:
                results = await self.retriever.search(
                    user_input.user_message, 
                    top_k=3
                )
                knowledge_context = self._format_knowledge(results)
            except Exception as e:
                # 检索失败不影响正常对话
                print(f"RAG检索失败: {e}")
        
        # 2. 调用父类的process方法（会调用_build_user_content）
        # 将knowledge_context传递给模板
        user_input.knowledge = knowledge_context
        
        return await super().async_process(user_input)
    
    def _format_knowledge(self, results: list) -> str:
        """格式化知识库检索结果"""
        if not results:
            return ""
        
        knowledge_text = "# 相关知识库内容\n\n"
        for i, r in enumerate(results, 1):
            knowledge_text += f"## 参考资料{i}: {r['title']}\n"
            knowledge_text += f"**来源**: {r['source_type']} - {r['source_file']}\n"
            knowledge_text += f"**相关度**: {r['score']:.2f}\n\n"
            knowledge_text += f"{r['content']}\n\n"
            knowledge_text += "---\n\n"
        
        return knowledge_text
    
    def _build_user_content(self, user_input: ChatAgentInput) -> str:
        """构建用户消息（传递knowledge到模板）"""
        content = f"# 群聊信息\n\n"
        content += f"群名: {user_input.group_name}\n"
        content += f"发言人: {user_input.sender_name}\n\n"
        
        # 添加知识库上下文
        if hasattr(user_input, 'knowledge') and user_input.knowledge:
            content += user_input.knowledge
        
        content += f"# 用户问题\n\n{user_input.user_message}"
        
        return content
    
    def _parse_response(self, content: str) -> BaseAgentOutput:
        """解析 LLM 响应"""
        reply = content.strip()
        
        if not reply:
            return ChatAgentOutput(
                hr=HR.E_INVALID_OUT,
                err_msg="LLM 返回了空响应",
                reply=""
            )
        
        return ChatAgentOutput(
            hr=HR.S_OK,
            err_msg=None,
            reply=reply
        )
```

**Step 4.2: 更新Prompt模板**

文件: `qywx_ai_bot/resource/chat_prompt.jinja`

```jinja
你是一个专业的企业微信客服机器人，负责回答用户关于教务管理系统的问题。

# 回复原则
1. **基于知识库**: 如果下方提供了相关知识库内容，请优先参考并基于其回答
2. **准确专业**: 回答要准确、专业，引用具体的功能说明或测试场景
3. **简洁友好**: 语言要简洁明了，态度友好
4. **承认不知**: 如果知识库和常识都无法回答，请诚实告知并建议查阅相关文档
```

**Step 4.3: 在Executor中初始化Retriever**

文件: `qywx_ai_bot/executor/llm_executor.py`

```python
# 修改LLMExecutor，初始化时传入retriever
from qywx_ai_bot.retriever.knowledge_retriever import KnowledgeRetriever
from qywx_ai_bot.config import ELASTICSEARCH_HOSTS, EMBEDDING_MODEL_NAME

class LLMExecutor(BaseExecutor):
    def __init__(self):
        super().__init__()
        # 初始化RAG检索器
        self.retriever = KnowledgeRetriever(
            es_hosts=ELASTICSEARCH_HOSTS,
            model_name=EMBEDDING_MODEL_NAME
        )
    
    async def _execute_internal(self, task: Task):
        # ... 原有逻辑
        
        # 创建ChatAgent时传入retriever
        agent = ChatAgent(retriever=self.retriever)
        
        # ... 后续处理
```

---

### Phase 5: 配置和依赖

**Step 5.1: 更新.env配置**

文件: `qywx_ai_bot/.env`

```bash
# 添加RAG相关配置
ELASTICSEARCH_HOSTS=localhost:9200
EMBEDDING_MODEL_NAME=shibing624/text2vec-base-chinese
```

**Step 5.2: 更新Config**

文件: `qywx_ai_bot/config.py`

```python
# 添加RAG配置
ELASTICSEARCH_HOSTS = os.getenv("ELASTICSEARCH_HOSTS", "localhost:9200")
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", "shibing624/text2vec-base-chinese")
```

**Step 5.3: 更新依赖**

文件: `pyproject.toml`

```toml
[tool.poetry.dependencies]
# 添加
sentence-transformers = "^2.2.0"
elasticsearch = "^8.11.0"
```

---

## 验证测试

### 测试脚本

文件: `scripts/test_rag.py`

```python
import asyncio
from qywx_ai_bot.retriever.knowledge_retriever import KnowledgeRetriever
from qywx_ai_bot.agent.chat_agent import ChatAgent, ChatAgentInput

async def test_retrieval():
    """测试检索功能"""
    retriever = KnowledgeRetriever()
    
    # 测试查询
    queries = [
        "如何设置毕业流程？",
        "论文批次怎么管理？",
        "学生如何申请毕业？"
    ]
    
    for query in queries:
        print(f"\n查询: {query}")
        print("=" * 50)
        results = await retriever.search(query, top_k=2)
        
        for i, r in enumerate(results, 1):
            print(f"\n结果{i}:")
            print(f"标题: {r['title']}")
            print(f"来源: {r['source_type']} - {r['source_file']}")
            print(f"相关度: {r['score']:.3f}")
            print(f"内容预览: {r['content'][:200]}...")
    
    await retriever.close()

async def test_agent():
    """测试Agent集成"""
    retriever = KnowledgeRetriever()
    agent = ChatAgent(retriever=retriever)
    
    user_input = ChatAgentInput(
        group_name="教务管理群",
        sender_name="张老师",
        user_message="学生怎么申请毕业？需要满足什么条件？"
    )
    
    result = await agent.async_process(user_input)
    
    print("\n用户问题:", user_input.user_message)
    print("\nAI回复:")
    print(result.reply)
    
    await retriever.close()

if __name__ == "__main__":
    print("=== 测试RAG检索 ===")
    asyncio.run(test_retrieval())
    
    print("\n\n=== 测试Agent集成 ===")
    asyncio.run(test_agent())
```

---

## 实施清单

- [ ] **Phase 1**: 启动ES + 安装依赖 + 配置
- [ ] **Phase 2**: 实现三个构建脚本并执行
- [ ] **Phase 3**: 实现检索器（embedding_client + knowledge_retriever）
- [ ] **Phase 4**: 修改ChatAgent + 更新Prompt + 修改Executor
- [ ] **Phase 5**: 运行测试脚本验证