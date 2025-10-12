"""SendExecutor 发送消息执行器"""
from qywx_ai_bot.executor.base_executor import BaseExecutor
from qywx_ai_bot.models import Task
from loguru import logger


class SendExecutor(BaseExecutor):
    """发送消息执行器"""
    
    async def do_execute(self, task: Task) -> str:
        """发送消息到 APP"""
        logger.info(f"SendExecutor: Processing task {task.id}")
        
        # TODO: 实现发送消息逻辑
        # 1. 解析 params 获取 group_name 和 content
        # 2. 调用 WebSocketHandler.send_message_to_app()
        # 3. 记录机器人回复到 chat_message 表
        
        return "Demo: Message sent"

