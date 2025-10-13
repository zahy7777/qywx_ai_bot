"""MessageExecutor 消息处理执行器"""
import time
from typing import Dict, Any, List
from loguru import logger

from qywx_ai_bot.executor.base_executor import BaseExecutor
from qywx_ai_bot.models import Task, TaskType, WorkToolSenderType
from qywx_ai_bot.services.chat_message_service import ChatMessageService
from qywx_ai_bot.services.redis_service import RedisService
from qywx_ai_bot.services.task_service import TaskService
from qywx_ai_bot.db import redis_client


class MessageExecutor(BaseExecutor):
    """消息处理执行器"""
    
    def _check_redis_health(self, robot_id: str, group_name: str) -> bool:
        """
        检查 Redis 健康状态
        
        如果 Redis 不可用或缓存为空，尝试重新初始化
        
        Returns:
            True: Redis 可用
            False: Redis 不可用（已降级）
        """
        try:
            # 检查 Redis 连接
            redis_client.ping()
            
            # 检查该群的缓存是否存在
            redis_key = f"worktool:messages:{robot_id}:{group_name}"
            cache_size = redis_client.zcard(redis_key)
            
            if cache_size == 0:
                logger.warning(f"Redis 缓存为空: robot_id={robot_id}, group={group_name}，尝试重新初始化")
                self._reinit_group_cache(robot_id, group_name)
            
            return True
            
        except Exception as e:
            logger.error(f"Redis 健康检查失败: {e}，将降级到仅数据库去重")
            return False
    
    def _reinit_group_cache(self, robot_id: str, group_name: str):
        """重新初始化群聊缓存"""
        try:
            messages = ChatMessageService.get_recent_messages(
                robot_id=robot_id,
                group_name=group_name,
                limit=100
            )
            
            if messages:
                fingerprints = [
                    (msg.fingerprint, int(msg.create_time.timestamp()))
                    for msg in messages
                ]
                
                RedisService.init_group_cache(
                    redis_client=redis_client,
                    robot_id=robot_id,
                    group_name=group_name,
                    fingerprints=fingerprints
                )
                logger.info(f"✅ Redis 缓存重新初始化成功: robot_id={robot_id}, group={group_name}")
            else:
                logger.info(f"该群暂无历史消息: robot_id={robot_id}, group={group_name}")
                
        except Exception as e:
            logger.error(f"重新初始化 Redis 缓存失败: {e}")
    
    async def do_execute(self, task: Task) -> str:
        """
        处理新消息
        
        核心逻辑：
        1. 解析 task.params 获取消息列表
        2. 遍历每条消息，计算指纹
        3. 写入 Redis ZSET（自动去重）
        4. 尝试写数据库（唯一约束去重）
        5. 如果成功写入，检查是否 @机器人
        6. 如果 @机器人，创建 LLM_REQUEST Task
        """
        robot_id = task.robot_id
        group_name = task.params.get('group_name', '')
        room_type = task.params.get('room_type', 1)
        message_list = task.params.get('message_list', [])
        
        logger.info(f"MessageExecutor: robot_id={robot_id}, group={group_name}, 收到{len(message_list)}条消息")
        
        # 健康检查：确保 Redis 可用且缓存已初始化
        redis_available = self._check_redis_health(robot_id, group_name)
        
        new_count = 0
        
        # ✅ 使用基准时间戳，确保消息顺序正确
        # message_list 从 APP 收到的顺序：旧消息在前，新消息在后
        base_timestamp = int(time.time())
        
        for index, msg in enumerate(message_list):
            # 只处理其他人的消息（sender=0）
            sender = msg.get('sender', 0)
            if sender != 0:
                continue
            
            # 提取发送人和内容
            name_list = msg.get('nameList', [])
            if not name_list:
                continue
            
            sender_name = name_list[0]
            
            # 提取消息内容
            content = self._extract_content(msg.get('itemMessageList', []))
            if not content:
                continue
            
            # 生成消息指纹
            fingerprint = ChatMessageService.generate_fingerprint(sender_name, content)
            
            # ✅ timestamp = base + index，确保列表中靠后的消息有更大的 score
            # 这样 Redis ZSET 中：score 越大 = 消息越新
            timestamp = base_timestamp + index
            
            # 【第一层防护】写入 Redis ZSET（允许并发，自动去重）
            if redis_available:
                try:
                    RedisService.add_message_fingerprint(
                        redis_client=redis_client,
                        robot_id=robot_id,
                        group_name=group_name,
                        fingerprint=fingerprint,
                        timestamp=timestamp
                    )
                except Exception as e:
                    logger.warning(f"Redis 写入失败: {e}，降级到仅数据库去重")
            
            # 【第二层防护】尝试写入数据库（唯一约束去重）
            message = ChatMessageService.create(
                robot_id=robot_id,
                group_name=group_name,
                sender_name=sender_name,
                content=content,
                room_type=room_type,
                text_type=msg.get('textType', 1),
                is_bot_reply=False,
                raw_message=msg
            )
            
            # 如果数据库写入成功，说明是真正的新消息
            if message:
                new_count += 1
                logger.info(f"新消息: {sender_name}: {content[:50]}...")
                
                # 检查是否 @机器人
                if self._is_at_robot(content):
                    logger.info(f"检测到 @机器人: {sender_name}: {content[:50]}...")
                    
                    # 获取trace_id并更新trace
                    trace_id = task.params.get('trace_id')
                    if trace_id:
                        try:
                            from qywx_ai_bot.services.trace_service import TraceService
                            # 更新用户消息内容
                            redis_client.hset(f'trace:{trace_id}', 'user_message', content[:500])
                        except Exception as e:
                            logger.error(f"[Trace] 更新消息内容失败: {e}")
                    
                    # 创建 LLM_REQUEST Task
                    TaskService.create_task(
                        robot_id=robot_id,
                        task_type=TaskType.LLM_REQUEST,
                        params={
                            'trace_id': trace_id,  # ← 继续传递trace_id
                            'group_name': group_name,
                            'user_message': content,
                            'sender_name': sender_name,
                            'message_id': message.id
                        }
                    )
        
        # 更新trace (message task完成)
        trace_id = task.params.get('trace_id')
        if trace_id:
            try:
                from qywx_ai_bot.services.trace_service import TraceService
                TraceService.update_message_task(redis_client, trace_id, task.id)
            except Exception as e:
                logger.error(f"[Trace] 更新trace失败: {e}")
        
        return f"处理 {new_count} 条新消息"
    
    def _extract_content(self, item_message_list: List[Dict[str, Any]]) -> str:
        """
        提取消息内容
        
        Args:
            item_message_list: itemMessageList 数组
        
        Returns:
            消息文本内容
        """
        content_parts = []
        
        for item in item_message_list:
            feature = item.get('feature', 0)
            
            # feature=2 表示消息内容
            if feature == 2:
                text = item.get('text', '')
                if text:
                    content_parts.append(text)
        
        return ''.join(content_parts)
    
    def _is_at_robot(self, content: str) -> bool:
        """
        检查消息是否 @机器人
        
        Args:
            content: 消息内容
        
        Returns:
            True: @了机器人
            False: 没有@
        """
        # TODO: 后续实现真正的检测逻辑
        # 临时简化：所有消息都认为 @了机器人
        return True

