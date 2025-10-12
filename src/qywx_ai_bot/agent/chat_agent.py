"""聊天 Agent 实现（RAG增强版）"""
from typing import Optional, TYPE_CHECKING
from pydantic import Field

from qywx_ai_bot.agent.base_agent import BaseAgent, BaseAgentInput, BaseAgentOutput, HR
from qywx_ai_bot.llm.client import ANTHROPIC_CLIENT

if TYPE_CHECKING:
    from qywx_ai_bot.retriever.knowledge_retriever import KnowledgeRetriever


class ChatAgentInput(BaseAgentInput):
    """聊天 Agent 输入"""
    group_name: str = Field(description="群名")
    user_message: str = Field(description="用户消息内容")
    sender_name: str = Field(description="发送人姓名")
    knowledge: Optional[str] = Field(default="", description="检索到的知识库内容")


class ChatAgentOutput(BaseAgentOutput):
    """聊天 Agent 输出"""
    reply: str = Field(default="", description="AI 回复内容")


class ChatAgent(BaseAgent):
    """聊天 Agent（RAG增强版）"""
    
    def __init__(self, retriever: Optional['KnowledgeRetriever'] = None):
        """
        初始化ChatAgent
        
        Args:
            retriever: 知识检索器，如果提供则启用RAG功能
        """
        super().__init__(
            template_name="chat_prompt.jinja",
            llm=ANTHROPIC_CLIENT,
            model="claude-3-5-sonnet-20241022",
            has_sys_role=True,
            temperature=0.7,
            max_tokens=2000
        )
        self.retriever = retriever
    
    async def async_process(self, user_input: ChatAgentInput) -> ChatAgentOutput:
        """
        异步处理（带RAG检索）
        
        Args:
            user_input: 聊天输入
            
        Returns:
            聊天输出
        """
        # 1. 如果启用了RAG，进行知识检索
        if self.retriever:
            try:
                results = await self.retriever.search(
                    user_input.user_message, 
                    top_k=3
                )
                user_input.knowledge = self._format_knowledge(results)
            except Exception as e:
                # 检索失败不影响正常对话
                print(f"RAG检索失败: {e}")
                user_input.knowledge = ""
        
        # 2. 调用父类的async_process
        return await super().async_process(user_input)
    
    def _format_knowledge(self, results: list) -> str:
        """格式化知识库检索结果"""
        if not results:
            return ""
        
        knowledge_text = "# 相关知识库内容\n\n"
        for i, r in enumerate(results, 1):
            # 清理特殊字符，避免编码问题
            title = r['title'].replace('\xa0', ' ').replace('\u3000', ' ')
            content = r['content'].replace('\xa0', ' ').replace('\u3000', ' ')
            
            knowledge_text += f"## 参考资料{i}: {title}\n"
            knowledge_text += f"**来源**: {r['source_type']} - {r['source_file']}\n"
            knowledge_text += f"**相关度**: {r['score']:.2f}\n\n"
            knowledge_text += f"{content}\n\n"
            knowledge_text += "---\n\n"
        
        return knowledge_text
    
    def _build_user_content(self, user_input: ChatAgentInput) -> str:
        """
        构建用户消息（包含知识库内容）
        
        :param user_input: 聊天输入
        :return: 格式化的用户消息
        """
        content = f"# 群聊信息\n\n"
        content += f"群名: {user_input.group_name}\n"
        content += f"发言人: {user_input.sender_name}\n\n"
        
        # 添加知识库内容
        if user_input.knowledge:
            content += user_input.knowledge
        
        content += f"# 用户问题\n\n{user_input.user_message}"
        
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
