"""ChatMessage 模型"""
from sqlalchemy import Column, Integer, String, Boolean, TIMESTAMP, Index, JSON
from sqlalchemy.sql import func
from sqlalchemy.dialects.mysql import TEXT

from qywx_ai_bot.db import Base


class ChatMessage(Base):
    """聊天记录表"""
    __tablename__ = "chat_message"
    
    id = Column(Integer, primary_key=True, index=True)
    robot_id = Column(String(64), nullable=False, index=True, comment="机器人ID")
    group_name = Column(String(255), nullable=False, index=True, comment="群名")
    room_type = Column(Integer, nullable=False, comment="房间类型")
    sender_name = Column(String(255), nullable=False, comment="发送人姓名")
    content = Column(TEXT, nullable=False, comment="消息内容")
    text_type = Column(Integer, nullable=False, default=1, comment="消息类型")
    fingerprint = Column(String(64), nullable=False, index=True, comment="消息指纹")
    is_bot_reply = Column(Boolean, default=False, nullable=False, comment="是否机器人回复")
    raw_message = Column(JSON, nullable=True, comment="原始消息 JSON")
    create_time = Column(TIMESTAMP, server_default=func.now(), nullable=False)
    update_time = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now(), nullable=False)
    
    __table_args__ = (
        Index('idx_robot_group_fingerprint', 'robot_id', 'group_name', 'fingerprint', unique=True),
        Index('idx_robot_group_time', 'robot_id', 'group_name', 'create_time'),
    )

