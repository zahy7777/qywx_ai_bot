"""聊天 Agent 实现"""
from typing import Optional
from pydantic import Field

from qywx_ai_bot.agent.base_agent import BaseAgent, BaseAgentInput, BaseAgentOutput, HR
from qywx_ai_bot.llm.client import ANTHROPIC_CLIENT


class ChatAgentInput(BaseAgentInput):
    """聊天 Agent 输入"""
    group_name: str = Field(description="群名")
    user_message: str = Field(description="用户消息内容")
    sender_name: str = Field(description="发送人姓名")


class ChatAgentOutput(BaseAgentOutput):
    """聊天 Agent 输出"""
    reply: str = Field(default="", description="AI 回复内容")


class ChatAgent(BaseAgent):
    """聊天 Agent"""
    
    def __init__(self):
        super().__init__(
            template_name="chat_prompt.jinja",
            llm=ANTHROPIC_CLIENT,
            model="claude-3-5-sonnet-20241022",
            has_sys_role=True,
            temperature=0.7,
            max_tokens=2000
        )
    
    def _build_user_content(self, user_input: ChatAgentInput) -> str:
        """
        构建用户消息
        
        :param user_input: 聊天输入
        :return: 格式化的用户消息
        """
        content = f"# 群聊信息\n\n"
        content += f"群名: {user_input.group_name}\n"
        content += f"发言人: {user_input.sender_name}\n\n"
        content += f"# 用户消息\n\n{user_input.user_message}"
        
        return content
    
    def _parse_response(self, content: str) -> BaseAgentOutput:
        """
        解析 LLM 响应
        
        :param content: LLM 响应内容
        :return: 聊天输出
        """
        # 直接使用 LLM 的响应作为回复
        # 清理可能的前后空格
        reply = content.strip()
        
        if not reply:
            return ChatAgentOutput(
                hr=HR.E_INVALID_OUT,
                err_msg="LLM 返回了空响应",
                reply=""
            )
        
        return ChatAgentOutput(
            hr=HR.S_OK,
            err_msg=None,
            reply=reply
        )
