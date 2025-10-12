"""BotReply 服务"""
from typing import Optional
from datetime import datetime
from loguru import logger

from qywx_ai_bot.models import BotReply
from qywx_ai_bot.db import SessionLocal


class BotReplyService:
    """机器人回复服务"""
    
    @staticmethod
    def create(
        robot_id: str,
        group_name: str,
        reply_to_message_id: int,
        content: str,
        llm_task_id: Optional[int] = None,
        send_task_id: Optional[int] = None,
        at_user: Optional[str] = None
    ) -> BotReply:
        """
        创建回复记录（status=pending）
        
        Args:
            robot_id: 机器人ID
            group_name: 群名
            reply_to_message_id: 回复的消息ID
            content: 回复内容
            llm_task_id: LLM任务ID
            send_task_id: 发送任务ID
            at_user: @的用户
        
        Returns:
            创建的 BotReply 对象
        """
        with SessionLocal() as session:
            reply = BotReply(
                robot_id=robot_id,
                group_name=group_name,
                reply_to_message_id=reply_to_message_id,
                content=content,
                llm_task_id=llm_task_id,
                send_task_id=send_task_id,
                at_user=at_user,
                status='pending'
            )
            session.add(reply)
            session.commit()
            session.refresh(reply)
            
            logger.info(f"创建回复记录: reply_id={reply.id}, robot_id={robot_id}, group={group_name}, status=pending")
            return reply
    
    @staticmethod
    def mark_sent(reply_id: int, message_id: str) -> bool:
        """
        标记为已发送（status=sent）
        
        Args:
            reply_id: 回复记录ID
            message_id: 消息ID
        
        Returns:
            是否更新成功
        """
        with SessionLocal() as session:
            result = session.query(BotReply).filter(
                BotReply.id == reply_id
            ).update({
                'status': 'sent',
                'message_id': message_id,
                'sent_at': datetime.now()
            })
            session.commit()
            
            if result > 0:
                logger.info(f"回复已发送: reply_id={reply_id}, message_id={message_id}, status=sent")
            return result > 0
    
    @staticmethod
    def mark_failed(reply_id: int, error_reason: str, error_code: Optional[int] = None) -> bool:
        """
        标记为失败（status=failed）
        
        Args:
            reply_id: 回复记录ID
            error_reason: 错误原因
            error_code: 错误码
        
        Returns:
            是否更新成功
        """
        with SessionLocal() as session:
            result = session.query(BotReply).filter(
                BotReply.id == reply_id
            ).update({
                'status': 'failed',
                'error_code': error_code,
                'error_reason': error_reason
            })
            session.commit()
            
            if result > 0:
                logger.error(f"回复失败: reply_id={reply_id}, error_code={error_code}, error_reason={error_reason}")
            return result > 0
    
    @staticmethod
    def mark_confirmed_by_id(reply_id: int, error_code: int, error_reason: Optional[str] = None) -> bool:
        """
        根据 bot_reply_id 和 error_code 更新状态
        
        Args:
            reply_id: 回复记录ID
            error_code: 错误码（0表示成功）
            error_reason: 错误原因
        
        Returns:
            是否更新成功
        """
        with SessionLocal() as session:
            if error_code == 0:
                # 成功
                result = session.query(BotReply).filter(
                    BotReply.id == reply_id
                ).update({
                    'status': 'confirmed',
                    'confirmed_at': datetime.now(),
                    'error_code': error_code
                })
                if result > 0:
                    logger.info(f"回复已确认: reply_id={reply_id}, status=confirmed")
            else:
                # 失败
                result = session.query(BotReply).filter(
                    BotReply.id == reply_id
                ).update({
                    'status': 'failed',
                    'error_code': error_code,
                    'error_reason': error_reason
                })
                if result > 0:
                    logger.error(f"回复失败: reply_id={reply_id}, error_code={error_code}, error_reason={error_reason}")
            
            session.commit()
            return result > 0

