"""MessageExecutor 消息处理执行器"""
from qywx_ai_bot.executor.base_executor import BaseExecutor
from qywx_ai_bot.models import Task
from loguru import logger


class MessageExecutor(BaseExecutor):
    """消息处理执行器"""
    
    async def do_execute(self, task: Task) -> str:
        """处理新消息"""
        logger.info(f"MessageExecutor: Processing task {task.id}")
        
        # TODO: 实现消息处理逻辑
        # 1. 解析 params 获取 message_list
        # 2. 过滤新消息（Redis 指纹去重）
        # 3. 写入 chat_message 表
        # 4. 检查是否 @机器人
        # 5. 创建 LLM_REQUEST Task
        
        return "Demo: Processed 0 new messages"

