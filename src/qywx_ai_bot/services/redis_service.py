"""Redis 服务"""
import time
from typing import List, Tuple
from loguru import logger


class RedisService:
    """Redis 消息指纹管理服务"""
    
    @staticmethod
    def add_message_fingerprint(
        redis_client,
        robot_id: str,
        group_name: str,
        fingerprint: str,
        timestamp: int = None
    ):
        """
        添加消息指纹到 Redis ZSET
        
        Args:
            redis_client: Redis 客户端
            robot_id: 机器人 ID
            group_name: 群名
            fingerprint: 消息指纹
            timestamp: 时间戳（默认当前时间）
        """
        if timestamp is None:
            timestamp = int(time.time())
        
        redis_key = f"worktool:messages:{robot_id}:{group_name}"
        
        # 添加到 ZSET（自动去重，同一 fingerprint 会更新 score）
        redis_client.zadd(redis_key, {fingerprint: timestamp})
        
        # 保留最新 100 条（删除 rank 0 到 -101，即倒数第101之前的）
        redis_client.zremrangebyrank(redis_key, 0, -101)
        
        # ⚠️ 不设置过期时间（避免指纹丢失导致重复判定）
    
    @staticmethod
    def init_group_cache(
        redis_client,
        robot_id: str,
        group_name: str,
        fingerprints: List[Tuple[str, float]]
    ):
        """
        启动时批量初始化群聊的消息指纹缓存
        
        Args:
            redis_client: Redis 客户端
            robot_id: 机器人 ID
            group_name: 群名
            fingerprints: [(fingerprint, timestamp), ...] 列表，按时间倒序
        """
        if not fingerprints:
            return
        
        redis_key = f"worktool:messages:{robot_id}:{group_name}"
        
        # 删除旧数据
        redis_client.delete(redis_key)
        
        # 批量添加到 ZSET（使用字典格式）
        mapping = {fp: ts for fp, ts in fingerprints}
        redis_client.zadd(redis_key, mapping)
        
        logger.info(f"Redis 初始化群聊: robot_id={robot_id}, group={group_name}, 消息数={len(fingerprints)}")
    
    @staticmethod
    def check_fingerprint_exists(
        redis_client,
        robot_id: str,
        group_name: str,
        fingerprint: str
    ) -> bool:
        """
        检查消息指纹是否已存在
        
        Args:
            redis_client: Redis 客户端
            robot_id: 机器人 ID
            group_name: 群名
            fingerprint: 消息指纹
        
        Returns:
            True: 已存在
            False: 不存在
        """
        redis_key = f"worktool:messages:{robot_id}:{group_name}"
        score = redis_client.zscore(redis_key, fingerprint)
        return score is not None
