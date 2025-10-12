"""WorkTool 消息发送工具类"""
import time
import uuid
from typing import Optional, List, Dict, Any
from loguru import logger

from qywx_ai_bot.models import WorkToolMessageType, WorkToolSocketType


class WorkToolSender:
    """WorkTool 消息发送工具"""
    
    @staticmethod
    def _generate_message_id() -> str:
        """生成消息 ID（格式：YYYY-MM-DD#HH:mm:ss#UUID）"""
        timestamp = time.strftime("%Y-%m-%d#%H:%M:%S")
        return f"{timestamp}#{uuid.uuid4().hex[:8]}"
    
    @staticmethod
    def build_command(
        command_type: int,
        group_name: Optional[str] = None,
        content: Optional[str] = None,
        meta: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        构建 WorkTool 指令包
        
        Args:
            command_type: 指令类型（WorkToolMessageType）
            group_name: 群名
            content: 消息内容
            meta: 自定义元信息
            **kwargs: 其他字段（at, atList, receivedName 等）
        
        Returns:
            完整的指令包字典
        """
        message_id = WorkToolSender._generate_message_id()
        
        # 构建内层消息
        inner_message = {
            "type": command_type,
            "messageId": message_id,
            "apiSend": 1,
        }
        
        # 添加可选字段
        if group_name:
            inner_message["titleList"] = [group_name]
        if content:
            inner_message["receivedContent"] = content
        if meta:
            inner_message["meta"] = meta
        
        # 添加额外参数
        inner_message.update(kwargs)
        
        # 构建外层包装
        command = {
            "socketType": WorkToolSocketType.MESSAGE_LIST,
            "messageId": message_id,
            "apiSend": 1,
            "encryptType": 0,
            "list": [inner_message]
        }
        
        if meta:
            command["meta"] = meta
        
        return command
    
    @staticmethod
    def send_message(
        robot_id: str,
        group_name: str,
        content: str,
        at: Optional[str] = None,
        at_list: Optional[List[str]] = None,
        meta: Optional[str] = None
    ) -> str:
        """
        发送消息到群聊（type=203）
        
        Args:
            robot_id: 机器人 ID
            group_name: 群名
            content: 消息内容
            at: 要 @ 的单个昵称
            at_list: 要 @ 的多个昵称列表
            meta: 自定义元信息
        
        Returns:
            消息 ID
        """
        logger.info(f"[发送消息API] 开始构建指令")
        logger.info(f"  robot_id: {robot_id}")
        logger.info(f"  群名: {group_name}")
        logger.info(f"  内容: {content}")
        logger.info(f"  @: {at}")
        
        command = WorkToolSender.build_command(
            command_type=WorkToolMessageType.SEND_MESSAGE,
            group_name=group_name,
            content=content,
            meta=meta,
            at=at,
            atList=at_list
        )
        
        message_id = command["messageId"]
        logger.info(f"[发送消息API] 指令已构建: message_id={message_id}")
        logger.info(f"[发送消息API] 指令内容: {command}")
        
        # 导入放在这里避免循环依赖
        from qywx_ai_bot.handlers.websocket_handler import WebSocketHandler
        
        logger.info(f"[发送消息API] 调用 WebSocketHandler.send_command()")
        result = WebSocketHandler.send_command(robot_id, command)
        
        if result:
            logger.info(f"[发送消息API] ✅ 指令发送成功: message_id={message_id}")
            return message_id
        else:
            logger.error(f"[发送消息API] ❌ 指令发送失败: message_id={message_id}")
            raise Exception(f"Robot {robot_id} WebSocket 连接不存在或发送失败")
    
    @staticmethod
    def recall_message(
        robot_id: str,
        group_name: str,
        original_content: str,
        sender_name: str = "机器人",
        text_type: int = 1,
        meta: Optional[str] = None
    ) -> str:
        """
        撤回消息（type=226）
        
        Args:
            group_name: 群名
            original_content: 要撤回的消息内容
            sender_name: 发送人姓名
            text_type: 消息类型
            meta: 自定义元信息
        
        Returns:
            消息 ID
        """
        command = WorkToolSender.build_command(
            command_type=WorkToolMessageType.RECALL_MESSAGE,
            group_name=group_name,
            meta=meta,
            receivedName=sender_name,
            originalContent=original_content,
            textType=text_type
        )
        
        from qywx_ai_bot.handlers.websocket_handler import WebSocketHandler
        WebSocketHandler.send_command(robot_id, command)
        
        logger.info(f"撤回消息: robot_id={robot_id}, group={group_name}, content={original_content[:50]}...")
        return command["messageId"]
    
    @staticmethod
    def stop_and_go_home(robot_id: str, meta: Optional[str] = None) -> str:
        """
        停止所有任务并返回首页（type=201）
        
        Args:
            robot_id: 机器人 ID
            meta: 自定义元信息
        
        Returns:
            消息 ID
        """
        command = WorkToolSender.build_command(
            command_type=WorkToolMessageType.STOP_AND_GO_HOME,
            meta=meta
        )
        
        from qywx_ai_bot.handlers.websocket_handler import WebSocketHandler
        WebSocketHandler.send_command(robot_id, command)
        
        logger.info(f"发送停止任务指令: robot_id={robot_id}")
        return command["messageId"]
    
    @staticmethod
    def clear_queue(robot_id: str, meta: Optional[str] = None) -> str:
        """
        清空客户端指令队列（type=304）
        
        Args:
            robot_id: 机器人 ID
            meta: 自定义元信息
        
        Returns:
            消息 ID
        """
        command = WorkToolSender.build_command(
            command_type=WorkToolMessageType.ROBOT_QUEUE_CLEAR,
            meta=meta
        )
        
        from qywx_ai_bot.handlers.websocket_handler import WebSocketHandler
        WebSocketHandler.send_command(robot_id, command)
        
        logger.info(f"发送清空队列指令: robot_id={robot_id}")
        return command["messageId"]

