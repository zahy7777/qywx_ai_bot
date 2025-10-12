"""BaseExecutor 抽象基类"""
from abc import ABC, abstractmethod
from loguru import logger
from qywx_ai_bot.models import Task


class BaseExecutor(ABC):
    """执行器基类"""
    
    async def execute(self, task: Task) -> str:
        """执行任务（带重试机制）"""
        retry_times = self.retry_times() - task.retry_count
        
        while retry_times >= 0:
            try:
                return await self.do_execute(task)
            except Exception as e:
                logger.exception(f"Execute failed, retry left: {retry_times}")
                task.retry_count += 1
                retry_times -= 1
                
                if retry_times < 0:
                    raise e
        
        return ""
    
    @abstractmethod
    async def do_execute(self, task: Task) -> str:
        """子类实现具体逻辑"""
        pass
    
    def retry_times(self) -> int:
        """可重写重试次数"""
        return 3

