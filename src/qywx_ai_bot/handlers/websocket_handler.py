"""WebSocket Handler"""
import json
import tornado.websocket
from loguru import logger
from typing import Optional


class WebSocketHandler(tornado.websocket.WebSocketHandler):
    """WebSocket 消息处理器"""
    
    # 存储所有活跃连接
    connections = set()
    
    def open(self):
        """连接建立"""
        WebSocketHandler.connections.add(self)
        logger.info("WebSocket connected")
        # TODO: 发送连接成功消息
    
    def on_message(self, message: str):
        """接收消息"""
        logger.info(f"Received message: {message}")
        # TODO: 解析消息并创建 Task
        pass
    
    def on_close(self):
        """连接关闭"""
        WebSocketHandler.connections.discard(self)
        logger.info("WebSocket disconnected")
    
    def check_origin(self, origin: str) -> bool:
        """检查跨域"""
        return True
    
    @classmethod
    async def send_message_to_app(cls, group_name: str, content: str):
        """发送消息到 APP"""
        # TODO: 构造 WeworkMessageBean 并发送到所有连接
        logger.info(f"Send message to {group_name}: {content}")
        pass

