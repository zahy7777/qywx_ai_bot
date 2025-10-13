"""数据库连接"""
import redis
from sqlalchemy import create_engine, MetaData
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

from qywx_ai_bot.config import settings

# 创建数据库引擎（优化连接池配置）
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,      # 连接健康检查
    pool_recycle=3600,       # 1小时回收连接
    pool_size=50,            # 连接池大小（支持50个并发）
    max_overflow=50,         # 额外溢出连接
    echo=False
)

# 会话工厂
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    expire_on_commit=False
)

# ORM 基类
Base = declarative_base()
metadata = MetaData()

# Redis 客户端
redis_client = redis.Redis(
    host=settings.redis_host,
    port=settings.redis_port,
    db=settings.redis_db,
    password=settings.redis_password if settings.redis_password else None,
    decode_responses=True  # 自动解码为字符串
)

