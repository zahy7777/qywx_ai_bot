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
            RedisService.add_message_fingerprint(
                redis_client=redis_client,
                robot_id=robot_id,
                group_name=group_name,
                fingerprint=fingerprint,
                timestamp=timestamp
            )
            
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
                    
                    # 创建 LLM_REQUEST Task
                    TaskService.create_task(
                        robot_id=robot_id,
                        task_type=TaskType.LLM_REQUEST,
                        params={
                            'group_name': group_name,
                            'user_message': content,
                            'sender_name': sender_name,
                            'message_id': message.id
                        }
                    )
        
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
        # 可以根据实际情况调整 @机器人的关键词
        keywords = ['@机器人', '@AI', '@bot', '@助手']
        
        for keyword in keywords:
            if keyword in content:
                return True
        
        return False

