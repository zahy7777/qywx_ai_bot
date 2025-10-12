"""LLM 客户端工厂"""
import httpx
from httpx import AsyncClient, Timeout
from langfuse.openai import AsyncOpenAI

from qywx_ai_bot.config import settings


class LLMFactory:
    """LLM 客户端工厂类"""
    
    @classmethod
    def anthropic_gpt(cls, **kwargs):
        """
        创建 Anthropic 客户端（通过 OpenAI 兼容接口）
        
        :param kwargs: 额外的客户端配置参数
        :return: AsyncOpenAI 客户端实例
        """
        return AsyncOpenAI(
            api_key=settings.anthropic_api_key,
            base_url=settings.anthropic_base_url,
            timeout=Timeout(500),
            **kwargs
        )
    
    @classmethod
    def openai_gpt(cls, **kwargs):
        """
        创建 OpenAI 客户端
        
        :param kwargs: 额外的客户端配置参数
        :return: AsyncOpenAI 客户端实例
        """
        return AsyncOpenAI(
            api_key=settings.openai_api_key,
            http_client=AsyncClient(
                transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0"),
            ) if settings.openai_api_key else None,
            timeout=Timeout(500),
            **kwargs
        )

