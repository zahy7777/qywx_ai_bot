"""Agent 基类"""
import time
from abc import ABC, abstractmethod
from typing import List, Optional, Tuple, Any

from langfuse.decorators import observe, langfuse_context
from langfuse.openai import AsyncOpenAI
from pydantic import BaseModel, Field
from loguru import logger

from qywx_ai_bot.llm.client import ANTHROPIC_CLIENT
from qywx_ai_bot.utils.template_parser import get_template


class HR:
    """错误码定义"""
    S_OK = 0x00000000              # 成功
    E_FAILED = 0x80000000          # 失败
    E_INVALID_ARG = 0x80070000     # 参数错误
    E_INVALID_OUT = 0x80060000     # 输出解析错误
    E_LLM_EXCEPTION = 0x80050000   # LLM 异常


class BaseAgentInput(BaseModel):
    """Agent 输入基类"""
    history_messages_in_asc: List[Tuple[str, str]] = Field(
        default=[], 
        description="历史消息, Tuple[用户消息, AI消息]"
    )
    
    def append_history(self, pre_user_input: str, pre_agent_response: str):
        """添加历史消息"""
        if not self.history_messages_in_asc:
            self.history_messages_in_asc = []
        self.history_messages_in_asc.append((pre_user_input, pre_agent_response))


class BaseAgentOutput(BaseModel):
    """Agent 输出基类"""
    hr: int = Field(default=HR.S_OK, description="错误码")
    err_msg: Optional[str] = Field(default=None, description="错误信息")


class BaseAgent(ABC):
    """Agent 抽象基类"""
    
    def __init__(self, template_name: str, llm=ANTHROPIC_CLIENT, model: str = "claude-3-5-sonnet-20241022", 
                 has_sys_role: bool = True, **kwargs):
        """
        初始化 Agent
        
        :param template_name: Jinja2 模板文件名（无需路径）
        :param llm: LLM 客户端实例
        :param model: 模型名称
        :param has_sys_role: 是否使用 system role
        :param kwargs: 传递给 LLM 的参数（temperature, max_tokens, stream 等）
        """
        self.system_template_name = template_name
        self.system_prompt = get_template(template_name, **kwargs)
        self.llm_client = llm
        self.has_sys_role = has_sys_role
        self.model = model
        self.kwargs = kwargs
        self.user_msg = None
    
    @abstractmethod
    def _build_user_content(self, user_input: BaseAgentInput) -> str:
        """
        构建用户消息（子类实现）
        
        :param user_input: Agent 输入
        :return: 用户消息内容
        """
        pass
    
    @abstractmethod
    def _parse_response(self, content: str) -> BaseAgentOutput:
        """
        解析 LLM 响应（子类实现）
        
        :param content: LLM 响应内容
        :return: Agent 输出
        """
        pass
    
    def _build_sys_content(self, agent_input: BaseAgentInput) -> str:
        """
        构建系统消息（可被子类重写）
        
        :param agent_input: Agent 输入
        :return: 系统消息内容
        """
        return self.system_prompt
    
    def _update_history(self, user_content: str, raw_response: str, 
                       agent_input: BaseAgentInput, agent_output: BaseAgentOutput):
        """
        更新历史消息（可被子类重写）
        默认不做任何操作
        """
        pass
    
    def _build_openai_input_message(self, agent_input: BaseAgentInput, has_sys_role: bool) -> Tuple[List[dict], str]:
        """
        构建 OpenAI 格式的消息列表
        
        :param agent_input: Agent 输入
        :param has_sys_role: 是否使用 system role
        :return: (消息列表, 用户消息内容)
        """
        system_content = self._build_sys_content(agent_input)
        
        messages = [
            {
                "role": "system" if has_sys_role else "developer",
                "content": system_content
            }
        ]
        
        # 添加历史消息
        if agent_input.history_messages_in_asc:
            for user_msg, ai_msg in agent_input.history_messages_in_asc:
                messages.append({
                    "role": "user",
                    "content": user_msg
                })
                messages.append({
                    "role": "assistant",
                    "content": ai_msg
                })
        
        # 添加当前用户消息
        user_content = self.get_user_message(agent_input)
        messages.append({
            "role": "user",
            "content": user_content
        })
        
        return messages, user_content
    
    def set_user_msg(self, user_msg: str):
        """设置用户消息"""
        self.user_msg = user_msg
    
    def get_user_message(self, agent_input: BaseAgentInput) -> str:
        """获取用户消息"""
        if self.user_msg:
            return self.user_msg
        else:
            return self._build_user_content(agent_input)
    
    @observe(capture_input=False, capture_output=False)
    async def async_process(self, agent_input: BaseAgentInput) -> BaseAgentOutput:
        """
        调用 LLM（带重试机制和 Langfuse trace）
        
        :param agent_input: Agent 输入
        :return: Agent 输出
        """
        langfuse_context.update_current_observation(
            name=f"{type(self).__name__}",
        )
        
        MAX_RETRY = 3
        attempt = 0
        
        while attempt < MAX_RETRY:
            raw_response = ""
            result = None
            try:
                if isinstance(self.llm_client, AsyncOpenAI):
                    # OpenAI 兼容接口调用
                    messages, user_content = self._build_openai_input_message(agent_input, self.has_sys_role)
                    result = await self.llm_client.chat.completions.create(
                        model=self.model,
                        messages=messages,
                        **self.kwargs,
                    )
                    
                    # 处理流式输出
                    if self.kwargs.get("stream", False):
                        full_response = ""
                        start_time = time.time()
                        last_valid_chunk_time = start_time
                        total_timeout_seconds = 15 * 60  # 15 分钟总超时
                        chunk_timeout_seconds = 60  # 60 秒无数据超时
                        
                        async for chunk in result:
                            current_time = time.time()
                            
                            # 检查总超时
                            if current_time - start_time > total_timeout_seconds:
                                raise TimeoutError(f"Stream processing exceeded {total_timeout_seconds} seconds total timeout")
                            
                            # 提取内容
                            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content is not None:
                                content = chunk.choices[0].delta.content
                            else:
                                content = None
                            
                            if content:
                                full_response += content
                                last_valid_chunk_time = current_time
                            elif current_time - last_valid_chunk_time > chunk_timeout_seconds:
                                raise TimeoutError(f"No valid chunk received for {chunk_timeout_seconds} seconds")
                        
                        raw_response = full_response
                    else:
                        raw_response = result.choices[0].message.content
                else:
                    # 其他客户端（如 LangChain）
                    raise NotImplementedError("Only AsyncOpenAI client is supported")
                
                # 解析响应
                agent_output = self._parse_response(raw_response)
                self._update_history(user_content, raw_response, agent_input, agent_output)
                return agent_output
                
            except Exception as e:
                attempt += 1
                logger.exception(
                    f"Attempt {attempt} failed with error: {e}.\n result: \n{result}"
                )
                
                if attempt >= MAX_RETRY:
                    logger.info("Max retries reached. Raising exception.")
                    # 返回错误输出
                    return BaseAgentOutput(
                        hr=HR.E_LLM_EXCEPTION,
                        err_msg=str(e)
                    )
                else:
                    logger.info(f"Retrying in {2 ** attempt} seconds...")
                    time.sleep(2 ** attempt)  # 指数退避
