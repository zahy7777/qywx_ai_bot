"""TaskExecutor 任务轮询执行器（批量优化版）"""
import asyncio
from typing import List, Optional
from datetime import datetime
from loguru import logger

from qywx_ai_bot.services.task_service import TaskService
from qywx_ai_bot.executor.executor_factory import ExecutorFactory
from qywx_ai_bot.models import TaskStatus, TaskType, Task


class TaskExecutor:
    """任务执行器（支持批量调度）"""
    
    @staticmethod
    def start_job():
        """
        单任务模式（兼容旧版，保留用于多进程模式）
        Main Loop 核心逻辑（同步入口）
        """
        try:
            # 1. 获取 Ready 任务
            task = TaskService.get_ready_task()
            
            if not task:
                # 没有就绪任务
                return
            
            logger.info(f"[TaskExecutor] 获取到任务: id={task.id}, type={task.task_type}, robot_id={task.robot_id}")
            
            # 2. 标记为 Processing（乐观锁）
            if not TaskService.mark_processing(task.id, TaskStatus.READY):
                logger.warning(f"[TaskExecutor] 任务 {task.id} 状态已改变，跳过")
                return
            
            # 3. 执行任务
            TaskExecutor.execute_single_task(task)
                
        except Exception as e:
            logger.exception(f"TaskExecutor error: {e}")
    
    @staticmethod
    def start_job_batch(available_threads: int, max_batch_size: int = 50) -> Optional[List[Task]]:
        """
        批量调度模式（纯线程模式使用）
        
        Args:
            available_threads: 线程池可用容量
            max_batch_size: 单次最多查询的任务数
        
        Returns:
            成功标记的任务列表（待分发到线程池）
        """
        if available_threads <= 0:
            return None  # 线程池满了
        
        try:
            # 限制批量大小
            batch_size = min(available_threads, max_batch_size)
            
            # 批量查询任务
            tasks = TaskService.get_ready_tasks_batch(limit=batch_size)
            
            if not tasks:
                return None
            
            logger.info(f"[批量调度] 获取 {len(tasks)} 个 READY 任务")
            
            # 批量标记为 PROCESSING（原子操作）
            task_ids = [task.id for task in tasks]
            success_count = TaskService.batch_mark_processing(task_ids)
            
            if success_count > 0:
                logger.info(f"[批量调度] 成功标记 {success_count}/{len(tasks)} 个任务为 PROCESSING")
                # 返回成功标记的任务
                return tasks[:success_count]
            else:
                logger.warning(f"[批量调度] 所有任务都已被其他线程/进程抢占")
                return None
            
        except Exception as e:
            logger.exception(f"批量调度异常: {e}")
            return None
    
    @staticmethod
    def execute_single_task(task: Task):
        """
        执行单个任务（在工作线程中调用）
        
        Args:
            task: 任务对象（已经标记为 PROCESSING）
        
        注意：这个方法会在线程池的工作线程中执行，不会再创建新线程
        """
        try:
            logger.info(f"[执行任务] id={task.id}, type={task.task_type}, robot_id={task.robot_id}")
            
            # 1. 创建 Executor
            executor = ExecutorFactory.create_executor(TaskType(task.task_type))
            
            if not executor:
                logger.error(f"[执行任务] 无法创建 Executor: task_type={task.task_type}")
                TaskService.fail_task(task, f"Unknown task type: {task.task_type}")
                return
            
            # 2. 执行任务（在当前线程的事件循环中）
            try:
                # 使用 asyncio.run() 执行异步任务（符合 Lone_Star 规范）
                result = asyncio.run(executor.execute(task))
                
                # 3. 更新任务状态为完成
                TaskService.complete_task(task, result)
                logger.info(f"[任务完成] id={task.id}, result={result[:100] if result else 'None'}...")
                
            except Exception as e:
                logger.exception(f"[任务执行失败] id={task.id}, error={e}")
                TaskService.fail_task(task, str(e))
                
        except Exception as e:
            logger.exception(f"execute_single_task error: {e}")

