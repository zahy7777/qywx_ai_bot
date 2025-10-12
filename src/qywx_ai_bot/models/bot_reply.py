"""BotReply 模型"""
from sqlalchemy import Column, Integer, String, TIMESTAMP, ForeignKey, Index
from sqlalchemy.sql import func
from sqlalchemy.dialects.mysql import TEXT

from qywx_ai_bot.db import Base


class BotReply(Base):
    """机器人回复记录表"""
    __tablename__ = "bot_reply"
    
    id = Column(Integer, primary_key=True, index=True)
    robot_id = Column(String(64), nullable=False, comment="机器人ID")
    group_name = Column(String(255), nullable=False, comment="群名")
    reply_to_message_id = Column(Integer, ForeignKey('chat_message.id', ondelete='CASCADE'), nullable=False, comment="回复的消息ID")
    llm_task_id = Column(Integer, nullable=True, comment="LLM任务ID")
    send_task_id = Column(Integer, nullable=True, comment="发送任务ID")
    content = Column(TEXT, nullable=False, comment="回复内容")
    at_user = Column(String(255), nullable=True, comment="@的用户")
    status = Column(String(20), nullable=False, server_default='pending', comment="状态")
    error_code = Column(Integer, nullable=True, comment="错误码")
    error_reason = Column(TEXT, nullable=True, comment="错误原因")
    message_id = Column(String(100), nullable=True, comment="消息ID")
    created_at = Column(TIMESTAMP, server_default=func.now(), nullable=False)
    sent_at = Column(TIMESTAMP, nullable=True)
    confirmed_at = Column(TIMESTAMP, nullable=True)
    
    __table_args__ = (
        Index('idx_robot_group', 'robot_id', 'group_name'),
        Index('idx_status', 'status'),
        Index('idx_message_id', 'message_id'),
    )

