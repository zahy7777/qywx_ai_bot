"""BaseExecutor 抽象基类"""
from abc import ABC, abstractmethod
from loguru import logger
from qywx_ai_bot.models import Task


class BaseExecutor(ABC):
    """执行器基类"""
    
    async def execute(self, task: Task) -> str:
        """执行任务（带重试机制，符合 Lone_Star 规范）"""
        retry_times = self.retry_times() - task.retry_count
        
        if retry_times < 0:
            raise ValueError(f"Task retry times over limit: task_id={task.id}")
        
        while retry_times >= 0:
            try:
                return await self.do_execute(task)
            except Exception as e:
                logger.exception(f"Execute task failed, task: {task.id}, left retry times: {retry_times}")
                task.retry_count += 1
                retry_times -= 1
                
                if retry_times < 0:
                    raise e
    
    @abstractmethod
    async def do_execute(self, task: Task) -> str:
        """子类实现具体逻辑"""
        pass
    
    def retry_times(self) -> int:
        """可重写重试次数"""
        return 3

