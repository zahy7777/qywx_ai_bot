"""预定义的 LLM 客户端实例"""
from qywx_ai_bot.llm.factory import LLMFactory

# 预定义客户端实例
ANTHROPIC_CLIENT = LLMFactory.anthropic_gpt()
