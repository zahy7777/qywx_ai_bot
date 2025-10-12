"""RAG 知识库数据模型"""
from pydantic import BaseModel, Field
from typing import List, Optional
import uuid


class KnowledgeChunk(BaseModel):
    """知识块模型"""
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

