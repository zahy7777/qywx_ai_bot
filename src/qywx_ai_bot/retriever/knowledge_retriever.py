"""知识库检索器

基于Elasticsearch的向量检索
"""
from elasticsearch import AsyncElasticsearch
from typing import List, Dict
from qywx_ai_bot.retriever.embedding_client import EmbeddingClient
from qywx_ai_bot.config import settings


class KnowledgeRetriever:
    """知识库检索器"""
    
    def __init__(self, 
                 es_hosts: str = None,
                 es_username: str = None,
                 es_password: str = None,
                 model_name: str = None):
        """
        初始化检索器
        
        Args:
            es_hosts: ES地址，默认从配置读取
            es_username: ES用户名，默认从配置读取
            es_password: ES密码，默认从配置读取
            model_name: Embedding模型名称，默认从配置读取
        """
        # 使用配置或参数
        es_hosts = es_hosts or settings.elasticsearch_hosts
        es_username = es_username or settings.elasticsearch_username
        es_password = es_password or settings.elasticsearch_password
        model_name = model_name or settings.embedding_model_name
        
        # 初始化ES客户端
        if es_username and es_password:
            self.es = AsyncElasticsearch(
                [f"http://{es_hosts}"],
                basic_auth=(es_username, es_password)
            )
        else:
            self.es = AsyncElasticsearch([f"http://{es_hosts}"])
        
        # 初始化Embedding客户端
        self.embedding_client = EmbeddingClient(model_name)
        self.index_name = "knowledge_base"
    
    async def search(self, query: str, top_k: int = 3) -> List[Dict]:
        """
        纯向量检索 (Level 1)
        
        TODO: Level 2 - 混合检索 (BM25 + KNN)
        TODO: Level 3 - 添加 Rerank
        
        Args:
            query: 查询文本
            top_k: 返回结果数量
            
        Returns:
            检索结果列表，每个结果包含title, content, source_type, source_file, score
        """
        # 1. 生成query向量
        query_vector = self.embedding_client.encode_single(query)
        
        # 2. KNN检索
        try:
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
        except Exception as e:
            print(f"ES检索失败: {e}")
            return []
        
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

