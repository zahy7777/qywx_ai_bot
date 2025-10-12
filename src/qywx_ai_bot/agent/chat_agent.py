"""ChatAgent 聊天 Agent"""
from qywx_ai_bot.agent.base_agent import BaseAgent, BaseAgentInput, BaseAgentOutput
from pydantic import Field


class ChatAgentInput(BaseAgentInput):
    """聊天 Agent 输入"""
    group_name: str = Field(..., description="群名")
    user_message: str = Field(..., description="用户消息")
    sender_name: str = Field("", description="发送人姓名")


class ChatAgentOutput(BaseAgentOutput):
    """聊天 Agent 输出"""
    reply: str = Field("", description="回复内容")


class ChatAgent(BaseAgent):
    """聊天 Agent"""
    
    async def invoke(self, agent_input: ChatAgentInput) -> ChatAgentOutput:
        """生成回复"""
        # TODO: 实现 LLM 调用逻辑
        # 1. 构建 Prompt
        # 2. 调用 LLM
        # 3. 解析响应
        
        return ChatAgentOutput(reply=f"Demo reply to: {agent_input.user_message}")

