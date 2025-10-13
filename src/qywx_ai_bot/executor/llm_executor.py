"""LLMExecutor AI 回复生成执行器（RAG增强版）"""
from qywx_ai_bot.executor.base_executor import BaseExecutor
from qywx_ai_bot.models import Task, TaskType
from qywx_ai_bot.services.task_service import TaskService
from qywx_ai_bot.agent import ChatAgent, ChatAgentInput, HR
from qywx_ai_bot.retriever.knowledge_retriever import KnowledgeRetriever
from loguru import logger


class LLMExecutor(BaseExecutor):
    """LLM 执行器（RAG增强版）"""
    
    def __init__(self):
        """初始化执行器，创建知识检索器"""
        super().__init__()
        # 初始化知识检索器
        try:
            self.retriever = KnowledgeRetriever()
            logger.info("LLMExecutor: KnowledgeRetriever初始化成功")
        except Exception as e:
            logger.warning(f"LLMExecutor: KnowledgeRetriever初始化失败: {e}")
            self.retriever = None
    
    async def do_execute(self, task: Task) -> str:
        """生成 AI 回复"""
        logger.info(f"LLMExecutor: Processing task {task.id}")
        
        # 1. 提取参数
        group_name = task.params.get('group_name', '')
        sender_name = task.params.get('sender_name', '')
        user_message = task.params.get('user_message', '')
        message_id = task.params.get('message_id')
        
        logger.info(f"LLMExecutor: group={group_name}, sender={sender_name}, message_id={message_id}")
        
        # 2. 创建 ChatAgent（传入retriever）
        agent = ChatAgent(retriever=self.retriever)
        
        # 3. 构建输入
        agent_input = ChatAgentInput(
            group_name=group_name,
            user_message=user_message,
            sender_name=sender_name
        )
        
        # 4. 调用 Agent
        logger.info(f"LLMExecutor: Calling ChatAgent...")
        agent_output = await agent.async_process(agent_input)
        
        # 5. 检查错误
        if agent_output.hr != HR.S_OK:
            error_msg = f"ChatAgent failed: {agent_output.err_msg}"
            logger.error(error_msg)
            raise Exception(error_msg)
        
        # 6. 提取回复内容
        llm_response = agent_output.reply
        logger.info(f"LLMExecutor: 生成回复: {llm_response[:100]}...")
        
        # 6.5. 格式化最终消息内容（空行 + 用户问题 + 分隔线 + AI回复）
        formatted_content = f"\n{user_message}\n------------------\n{llm_response}"
        
        # 7. 创建 SEND_MESSAGE Task
        trace_id = task.params.get('trace_id')
        TaskService.create_task(
            robot_id=task.robot_id,
            task_type=TaskType.SEND_MESSAGE,
            params={
                'trace_id': trace_id,  # ← 继续传递trace_id
                'group_name': group_name,
                'content': formatted_content,
                'at': sender_name,
                'reply_to_message_id': message_id,
                'llm_task_id': task.id
            }
        )
        
        # 更新trace (llm task完成)
        if trace_id:
            try:
                from qywx_ai_bot.services.trace_service import TraceService
                from qywx_ai_bot.db import redis_client
                TraceService.update_llm_task(redis_client, trace_id, task.id)
            except Exception as e:
                logger.error(f"[Trace] 更新trace失败: {e}")
        
        logger.info(f"LLMExecutor: 已创建 SEND_MESSAGE Task")
        
        return llm_response
    
    async def cleanup(self):
        """清理资源"""
        if self.retriever:
            try:
                await self.retriever.close()
                logger.info("LLMExecutor: KnowledgeRetriever已关闭")
            except Exception as e:
                logger.error(f"LLMExecutor: 关闭KnowledgeRetriever失败: {e}")
