"""Executor 工厂"""
from qywx_ai_bot.models import TaskType
from qywx_ai_bot.executor.base_executor import BaseExecutor
from qywx_ai_bot.executor.message_executor import MessageExecutor
from qywx_ai_bot.executor.llm_executor import LLMExecutor
from qywx_ai_bot.executor.send_executor import SendExecutor


class ExecutorFactory:
    """执行器工厂"""
    
    @staticmethod
    def create_executor(task_type: TaskType) -> BaseExecutor:
        """根据任务类型创建执行器（符合 Lone_Star 规范）"""
        if task_type == TaskType.NEW_MESSAGE:
            executor = MessageExecutor()
        elif task_type == TaskType.LLM_REQUEST:
            executor = LLMExecutor()
        elif task_type == TaskType.SEND_MESSAGE:
            executor = SendExecutor()
        else:
            raise ValueError(f"Unknown task type: {task_type}")
        
        return executor

