"""TaskExecutor 任务轮询执行器"""
import asyncio
from datetime import datetime
from loguru import logger

from qywx_ai_bot.services.task_service import TaskService
from qywx_ai_bot.executor.executor_factory import ExecutorFactory
from qywx_ai_bot.models import TaskStatus, TaskType


class TaskExecutor:
    """任务执行器"""
    
    @staticmethod
    def start_job():
        """Main Loop 核心逻辑（同步入口）"""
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
            
            # 3. 创建 Executor
            executor = ExecutorFactory.create_executor(TaskType(task.task_type))
            
            if not executor:
                logger.error(f"[TaskExecutor] 无法创建 Executor: task_type={task.task_type}")
                TaskService.fail_task(task, f"Unknown task type: {task.task_type}")
                return
            
            # 4. 执行任务（异步执行）
            try:
                # 使用 asyncio.run() 执行异步任务（符合 Lone_Star 规范）
                result = asyncio.run(executor.execute(task))
                
                # 5. 更新任务状态为完成
                TaskService.complete_task(task, result)
                logger.info(f"[TaskExecutor] 任务完成: id={task.id}, result={result[:100]}...")
                
            except Exception as e:
                logger.exception(f"[TaskExecutor] 任务执行失败: id={task.id}, error={e}")
                TaskService.fail_task(task, str(e))
                
        except Exception as e:
            logger.exception(f"TaskExecutor error: {e}")

