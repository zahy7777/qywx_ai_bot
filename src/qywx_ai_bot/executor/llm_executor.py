"""LLMExecutor AI 回复生成执行器"""
from qywx_ai_bot.executor.base_executor import BaseExecutor
from qywx_ai_bot.models import Task
from loguru import logger


class LLMExecutor(BaseExecutor):
    """LLM 执行器"""
    
    async def do_execute(self, task: Task) -> str:
        """生成 AI 回复"""
        logger.info(f"LLMExecutor: Processing task {task.id}")
        
        # TODO: 实现 LLM 调用逻辑
        # 1. 解析 params 获取 user_message
        # 2. 调用 Agent 生成回复
        # 3. 创建 SEND_MESSAGE Task
        
        return "Demo: Generated reply"

