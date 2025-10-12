"""LLMExecutor AI 回复生成执行器"""
from qywx_ai_bot.executor.base_executor import BaseExecutor
from qywx_ai_bot.models import Task, TaskType
from qywx_ai_bot.services.task_service import TaskService
from loguru import logger


class LLMExecutor(BaseExecutor):
    """LLM 执行器"""
    
    async def do_execute(self, task: Task) -> str:
        """生成 AI 回复"""
        logger.info(f"LLMExecutor: Processing task {task.id}")
        
        # 1. 提取参数
        group_name = task.params.get('group_name', '')
        sender_name = task.params.get('sender_name', '')
        user_message = task.params.get('user_message', '')
        message_id = task.params.get('message_id')
        
        logger.info(f"LLMExecutor: group={group_name}, sender={sender_name}, message_id={message_id}")
        
        # 2. 简化实现：直接拼接（后续可替换为真正的 LLM 调用）
        llm_response = f"你好{user_message}"
        
        logger.info(f"LLMExecutor: 生成回复: {llm_response[:50]}...")
        
        # 3. 创建 SEND_MESSAGE Task
        TaskService.create_task(
            robot_id=task.robot_id,
            task_type=TaskType.SEND_MESSAGE,
            params={
                'group_name': group_name,
                'content': llm_response,
                'at': sender_name,
                'reply_to_message_id': message_id,
                'llm_task_id': task.id
            }
        )
        
        logger.info(f"LLMExecutor: 已创建 SEND_MESSAGE Task")
        
        return llm_response

