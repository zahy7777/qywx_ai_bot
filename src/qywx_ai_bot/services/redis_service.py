"""Redis 服务"""
from typing import List
import redis
from qywx_ai_bot.config import settings


class RedisService:
    """Redis 缓存服务"""
    
    def __init__(self):
        """初始化 Redis 连接"""
        # TODO: 实现 Redis 连接
        self.client = None
    
    def get_group_key(self, group_name: str) -> str:
        """获取群聊消息指纹的 Redis Key"""
        # TODO: 实现 URL encode
        return f"worktool:group:messages:{group_name}"
    
    def is_message_processed(self, group_name: str, fingerprint: str) -> bool:
        """检查消息是否已处理"""
        # TODO: 实现 Redis 查找
        return False
    
    def mark_message_processed(self, group_name: str, fingerprint: str):
        """标记消息已处理"""
        # TODO: 实现 LPUSH + LTRIM
        pass
    
    def init_group_cache(self, group_name: str, fingerprints: List[str]):
        """初始化群聊缓存"""
        # TODO: 实现批量 LPUSH
        pass
    
    def clear_group_cache(self, group_name: str):
        """清空群聊缓存"""
        # TODO: 实现 DEL
        pass


# 全局 Redis 服务实例
redis_service = RedisService()

