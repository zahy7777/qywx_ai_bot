"""配置管理"""
import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    """应用配置"""
    
    # 数据库配置
    db_host: str = os.environ.get("QYWX_BOT_DB_HOST", "localhost")
    db_port: int = int(os.environ.get("QYWX_BOT_DB_PORT", "3306"))
    db_user: str = os.environ.get("QYWX_BOT_DB_USER", "root")
    db_password: str = os.environ.get("QYWX_BOT_DB_PASSWORD", "")
    db_name: str = os.environ.get("QYWX_BOT_DB_NAME", "qywx_ai_bot")
    
    # Redis 配置
    redis_host: str = os.environ.get("QYWX_BOT_REDIS_HOST", "localhost")
    redis_port: int = int(os.environ.get("QYWX_BOT_REDIS_PORT", "6379"))
    redis_db: int = int(os.environ.get("QYWX_BOT_REDIS_DB", "0"))
    redis_password: str = os.environ.get("QYWX_BOT_REDIS_PASSWORD", "")
    
    # LLM 配置
    openai_api_key: str = os.environ.get("OPENAI_API_KEY", "")
    anthropic_api_key: str = os.environ.get("ANTHROPIC_API_KEY", "")
    anthropic_base_url: str = os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com/v1")
    
    # Langfuse 配置
    langfuse_secret_key: str = os.environ.get("LANGFUSE_SECRET_KEY", "")
    langfuse_public_key: str = os.environ.get("LANGFUSE_PUBLIC_KEY", "")
    langfuse_host: str = os.environ.get("LANGFUSE_HOST", "")
    
    # 调度器配置
    worker_process_count: int = int(os.environ.get("WORKER_PROCESS_COUNT", "1"))
    worker_thread_count: int = int(os.environ.get("WORKER_THREAD_COUNT", "5"))
    polling_interval: float = float(os.environ.get("POLLING_INTERVAL", "3"))  # 支持小数
    max_batch_size: int = int(os.environ.get("MAX_BATCH_SIZE", "50"))
    
    # WebSocket 配置
    websocket_port: int = int(os.environ.get("WEBSOCKET_PORT", "16600"))
    
    # Elasticsearch 配置 (RAG)
    elasticsearch_hosts: str = os.environ.get("ELASTICSEARCH_HOSTS", "localhost:9200")
    elasticsearch_username: str = os.environ.get("ELASTICSEARCH_USERNAME", "elastic")
    elasticsearch_password: str = os.environ.get("ELASTICSEARCH_PASSWORD", "")
    
    # Embedding 模型配置 (RAG)
    embedding_model_name: str = os.environ.get("EMBEDDING_MODEL_NAME", "shibing624/text2vec-base-chinese")
    
    @property
    def database_url(self) -> str:
        """获取数据库连接 URL"""
        return f"mysql+pymysql://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}"


# 全局配置实例
settings = Settings()

