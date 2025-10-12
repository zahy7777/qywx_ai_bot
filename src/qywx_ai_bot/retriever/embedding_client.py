"""Embedding 客户端

使用 sentence-transformers 进行文本向量化
"""
from sentence_transformers import SentenceTransformer
from typing import List


class EmbeddingClient:
    """Embedding 客户端"""
    
    def __init__(self, model_name: str = 'shibing624/text2vec-base-chinese'):
        """
        初始化Embedding客户端
        
        Args:
            model_name: 模型名称，默认使用中文向量模型
        """
        self.model = SentenceTransformer(model_name)
        self.model_name = model_name
    
    def encode(self, texts: List[str]) -> List[List[float]]:
        """
        批量文本向量化
        
        Args:
            texts: 文本列表
            
        Returns:
            向量列表
        """
        embeddings = self.model.encode(texts)
        return [emb.tolist() for emb in embeddings]
    
    def encode_single(self, text: str) -> List[float]:
        """
        单个文本向量化
        
        Args:
            text: 文本
            
        Returns:
            向量
        """
        return self.encode([text])[0]

