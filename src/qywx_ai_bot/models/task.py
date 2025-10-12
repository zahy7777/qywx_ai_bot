"""Task 模型"""
from sqlalchemy import Column, Integer, String, JSON, TIMESTAMP, Index
from sqlalchemy.sql import func
from sqlalchemy.dialects.mysql import LONGTEXT

from qywx_ai_bot.db import Base


class Task(Base):
    """任务表"""
    __tablename__ = "task"
    
    id = Column(Integer, primary_key=True, index=True)
    robot_id = Column(String(64), nullable=False, index=True, comment="机器人ID")
    task_type = Column(Integer, nullable=False, index=True, comment="任务类型")
    status = Column(Integer, nullable=False, index=True, default=0, comment="任务状态")
    params = Column(JSON, nullable=True, comment="任务参数")
    result = Column(LONGTEXT, nullable=True, comment="执行结果")
    retry_count = Column(Integer, default=0, nullable=False, comment="重试次数")
    priority = Column(Integer, default=0, nullable=False, comment="优先级")
    create_time = Column(TIMESTAMP, server_default=func.now(), nullable=False)
    update_time = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now(), nullable=False)
    
    __table_args__ = (
        Index('idx_robot_status', 'robot_id', 'status'),
        Index('idx_robot_type_status', 'robot_id', 'task_type', 'status'),
    )

