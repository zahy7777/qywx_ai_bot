"""ChatMessage 服务"""
import hashlib
from typing import List, Dict, Any, Optional
from loguru import logger

from qywx_ai_bot.models import ChatMessage
from qywx_ai_bot.db import SessionLocal


class ChatMessageService:
    """聊天记录服务"""
    
    @staticmethod
    def generate_fingerprint(sender_name: str, content: str) -> str:
        """生成消息指纹 MD5(sender_name + "|" + content)"""
        raw = f"{sender_name}|{content}"
        return hashlib.md5(raw.encode('utf-8')).hexdigest()
    
    @staticmethod
    def create(
        robot_id: str,
        group_name: str, 
        sender_name: str, 
        content: str,
        room_type: int = 1, 
        text_type: int = 1, 
        is_bot_reply: bool = False,
        raw_message: Optional[Dict[str, Any]] = None
    ) -> Optional[ChatMessage]:
        """
        创建聊天记录（自动生成 fingerprint）
        返回 None 表示重复消息（违反唯一约束）
        """
        # 自动生成指纹
        fingerprint = ChatMessageService.generate_fingerprint(sender_name, content)
        
        with SessionLocal() as session:
            try:
                message = ChatMessage(
                    robot_id=robot_id,
                    group_name=group_name,
                    sender_name=sender_name,
                    content=content,
                    room_type=room_type,
                    text_type=text_type,
                    fingerprint=fingerprint,
                    is_bot_reply=is_bot_reply,
                    raw_message=raw_message
                )
                session.add(message)
                session.commit()
                session.refresh(message)
                
                logger.info(f"消息已保存: robot_id={robot_id}, group={group_name}, sender={sender_name}, is_bot={is_bot_reply}")
                return message
                
            except Exception as e:
                # 唯一约束冲突（重复消息）
                if 'Duplicate entry' in str(e) or 'IntegrityError' in str(type(e).__name__):
                    logger.debug(f"重复消息已跳过: robot_id={robot_id}, group={group_name}, sender={sender_name}")
                    return None
                else:
                    logger.error(f"保存消息失败: {e}")
                    raise
    
    @staticmethod
    def get_recent_messages(robot_id: str, group_name: str, limit: int = 100) -> List[ChatMessage]:
        """获取群聊最近的消息（按创建时间降序）"""
        with SessionLocal() as session:
            messages = session.query(ChatMessage).filter(
                ChatMessage.robot_id == robot_id,
                ChatMessage.group_name == group_name
            ).order_by(
                ChatMessage.create_time.desc()
            ).limit(limit).all()
            
            # 分离对象避免 session 关闭后无法访问
            for msg in messages:
                session.expunge(msg)
            
            return messages
    
    @staticmethod
    def get_all_groups(robot_id: Optional[str] = None) -> List[tuple]:
        """
        获取所有群聊（去重）
        
        Returns:
            [(robot_id, group_name), ...] 元组列表
        """
        with SessionLocal() as session:
            query = session.query(ChatMessage.robot_id, ChatMessage.group_name).distinct()
            
            if robot_id:
                query = query.filter(ChatMessage.robot_id == robot_id)
            
            result = query.all()
            return [(row[0], row[1]) for row in result]

