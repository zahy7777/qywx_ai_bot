"""Task 服务"""
from typing import Optional, Dict, Any
from datetime import datetime
from loguru import logger

from qywx_ai_bot.models import Task, TaskType, TaskStatus
from qywx_ai_bot.db import SessionLocal


class TaskService:
    """任务服务"""
    
    @staticmethod
    def create_task(robot_id: str, task_type: TaskType, params: Dict[str, Any], 
                   status: TaskStatus = TaskStatus.READY, priority: int = 0) -> Task:
        """创建任务并写入数据库"""
        with SessionLocal() as session:
            task = Task(
                robot_id=robot_id,
                task_type=task_type.value,
                status=status.value,
                params=params,
                priority=priority,
                retry_count=0,
                result=None
            )
            session.add(task)
            session.commit()
            session.refresh(task)
            
            # 提取群名用于日志
            group_name = params.get('group_name', 'N/A')
            logger.info(f"任务已创建: robot_id={robot_id}, task_id={task.id}, type={task_type.name}, 群名={group_name}")
            return task
    
    @staticmethod
    def get_ready_task(robot_id: Optional[str] = None) -> Optional[Task]:
        """获取一个就绪任务（按优先级降序，创建时间升序）"""
        with SessionLocal() as session:
            query = session.query(Task).filter(
                Task.status == TaskStatus.READY.value
            )
            
            # 如果指定 robot_id，则只获取该 robot 的任务
            if robot_id:
                query = query.filter(Task.robot_id == robot_id)
            
            task = query.order_by(
                Task.priority.desc(),
                Task.create_time.asc()
            ).first()
            
            if task:
                # 从 session 中分离，避免在 session 关闭后无法访问
                session.expunge(task)
            
            return task
    
    @staticmethod
    def mark_processing(task_id: int, old_status: TaskStatus) -> bool:
        """标记任务为执行中（乐观锁）"""
        with SessionLocal() as session:
            result = session.query(Task).filter(
                Task.id == task_id,
                Task.status == old_status.value
            ).update({
                'status': TaskStatus.PROCESSING.value,
                'update_time': datetime.now()
            })
            session.commit()
            
            return result > 0
    
    @staticmethod
    def complete_task(task: Task, result: Optional[str] = None):
        """完成任务"""
        with SessionLocal() as session:
            session.query(Task).filter(
                Task.id == task.id
            ).update({
                'status': TaskStatus.FINISHED.value,
                'result': result,
                'update_time': datetime.now()
            })
            session.commit()
            
            logger.info(f"任务已完成: id={task.id}")
    
    @staticmethod
    def fail_task(task: Task, error_msg: str):
        """任务失败"""
        with SessionLocal() as session:
            session.query(Task).filter(
                Task.id == task.id
            ).update({
                'status': TaskStatus.FAILED.value,
                'result': error_msg,
                'update_time': datetime.now()
            })
            session.commit()
            
            logger.error(f"任务失败: id={task.id}, error={error_msg}")

