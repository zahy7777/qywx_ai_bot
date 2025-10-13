"""Task 服务"""
from typing import Optional, Dict, Any, List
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
    
    @staticmethod
    def get_ready_tasks_batch(limit: int, robot_id: Optional[str] = None) -> List[Task]:
        """
        批量获取就绪任务（按优先级降序，创建时间升序）
        
        Args:
            limit: 最多获取的任务数
            robot_id: 可选的机器人ID过滤
        
        Returns:
            任务列表
        """
        with SessionLocal() as session:
            query = session.query(Task).filter(
                Task.status == TaskStatus.READY.value
            )
            
            # 如果指定 robot_id，则只获取该 robot 的任务
            if robot_id:
                query = query.filter(Task.robot_id == robot_id)
            
            tasks = query.order_by(
                Task.priority.desc(),
                Task.create_time.asc()
            ).limit(limit).all()
            
            # 从 session 中分离所有任务，避免在 session 关闭后无法访问
            for task in tasks:
                session.expunge(task)
            
            return tasks
    
    @staticmethod
    def batch_mark_processing(task_ids: List[int]) -> int:
        """
        批量标记任务为执行中（原子操作 + 乐观锁）
        
        Args:
            task_ids: 任务ID列表
        
        Returns:
            成功标记的任务数量
        """
        if not task_ids:
            return 0
        
        with SessionLocal() as session:
            count = session.query(Task).filter(
                Task.id.in_(task_ids),
                Task.status == TaskStatus.READY.value  # 乐观锁：只更新仍为READY状态的任务
            ).update({
                'status': TaskStatus.PROCESSING.value,
                'update_time': datetime.now()
            }, synchronize_session=False)
            session.commit()
            
            return count

