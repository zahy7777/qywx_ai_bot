"""BaseAgent 基类"""
from abc import ABC, abstractmethod
from typing import Any
from pydantic import BaseModel


class BaseAgentInput(BaseModel):
    """Agent 输入基类"""
    pass


class BaseAgentOutput(BaseModel):
    """Agent 输出基类"""
    success: bool = True
    error_msg: str = ""


class BaseAgent(ABC):
    """Agent 基类"""
    
    def __init__(self, model: str = "gpt-4"):
        self.model = model
    
    @abstractmethod
    async def invoke(self, agent_input: BaseAgentInput) -> BaseAgentOutput:
        """调用 Agent"""
        pass

