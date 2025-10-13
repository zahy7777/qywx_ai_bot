"""WebSocket Handler"""
import json
import time
import tornado.websocket
from loguru import logger
from typing import Dict, Any, List

from qywx_ai_bot.models import (
    TaskType, 
    TaskStatus, 
    WorkToolSocketType, 
    WorkToolMessageType,
    WorkToolSenderType
)
from qywx_ai_bot.services.task_service import TaskService


class WebSocketHandler(tornado.websocket.WebSocketHandler):
    """WebSocket 消息处理器"""
    
    # 存储所有活跃连接：robot_id -> WebSocketHandler
    connections = {}  # type: Dict[str, 'WebSocketHandler']
    
    def open(self, robot_id: str):
        """连接建立"""
        import os
        self.robot_id = robot_id
        WebSocketHandler.connections[robot_id] = self
        logger.info(f"WebSocket 连接建立，robot_id={robot_id}，当前连接数：{len(WebSocketHandler.connections)}")
        logger.info(f"[open] 当前进程 PID: {os.getpid()}, connections 对象 ID: {id(WebSocketHandler.connections)}")
        
        # 主动发送启动扫描指令，让 WorkTool 开始扫描消息
        self._send_start_loop_command()
    
    def on_message(self, message: str):
        """
        接收消息（核心路由方法）
        不处理业务逻辑，只负责解析和创建 Task
        """
        try:
            # 解析 JSON
            data = json.loads(message)
            socket_type = data.get('socketType', 0)
            
            # 根据 socketType 路由到不同处理器
            if socket_type == WorkToolSocketType.HEARTBEAT:
                self._handle_heartbeat(data)
            elif socket_type == WorkToolSocketType.MESSAGE_CONFIRM:
                self._handle_message_confirm(data)
            elif socket_type == WorkToolSocketType.MESSAGE_LIST:
                self._handle_message_list(data)
            elif socket_type == WorkToolSocketType.RAW_CONFIRM:
                self._handle_raw_confirm(data)
            else:
                logger.warning(f"未知 socketType: {socket_type}")
                
        except json.JSONDecodeError as e:
            logger.error(f"JSON 解析失败: {e}, 原始消息: {message[:200]}")
        except Exception as e:
            logger.exception(f"消息处理失败: {e}")
    
    def on_close(self):
        """连接关闭"""
        if hasattr(self, 'robot_id') and self.robot_id in WebSocketHandler.connections:
            del WebSocketHandler.connections[self.robot_id]
    
    def check_origin(self, origin: str) -> bool:
        """允许跨域连接"""
        return True
    
    def _send_start_loop_command(self):
        """发送启动消息扫描的指令（type=202 LOOP_RECEIVE_NEW_MESSAGE）"""
        message_id = f"start-loop-{self.robot_id}-{int(time.time())}"
        
        command = {
            "socketType": WorkToolSocketType.MESSAGE_LIST,
            "messageId": message_id,
            "list": [{
                "type": WorkToolMessageType.LOOP_RECEIVE_NEW_MESSAGE,
                "messageId": message_id
            }]
        }
        
        try:
            self.write_message(json.dumps(command, ensure_ascii=False))
            logger.info(f"[启动扫描] 已发送 LOOP_RECEIVE_NEW_MESSAGE 指令给 robot_id={self.robot_id}")
        except Exception as e:
            logger.error(f"[启动扫描] 发送指令失败: robot_id={self.robot_id}, error={e}")
    
    def _handle_heartbeat(self, data: Dict[str, Any]):
        """处理心跳包（socketType=0）"""
        # 心跳包无需处理，WebSocket 框架自动维持连接
        pass
    
    def _handle_message_confirm(self, data: Dict[str, Any]):
        """处理消息确认（socketType=1）APP 确认收到后端指令"""
        message_id = data.get('messageId')
        logger.info(f"APP 已确认收到指令: {message_id}")
        # 可选：更新 Task 状态为"已确认"，但当前不需要
    
    def _handle_message_list(self, data: Dict[str, Any]):
        """处理消息列表（socketType=2）核心业务入口"""
        message_list = data.get('list', [])
        
        for msg in message_list:
            msg_type = msg.get('type')
            
            if msg_type == WorkToolMessageType.TYPE_RECEIVE_MESSAGE_LIST:
                # 接收到聊天消息列表
                self._handle_receive_message_list(msg, data)
            elif msg_type == WorkToolMessageType.TYPE_CONSOLE_TOAST:
                # APP 执行结果回调
                self._handle_exec_callback(msg)
            elif msg_type in [WorkToolMessageType.ROBOT_LOG, WorkToolMessageType.ROBOT_ERROR_LOG]:
                # 机器人日志
                self._handle_robot_log(msg)
            else:
                logger.debug(f"忽略消息类型: {msg_type}")
    
    def _handle_receive_message_list(self, msg: Dict[str, Any], wrapper_data: Dict[str, Any]):
        """
        处理接收到的聊天消息列表（type=101）
        核心逻辑：立即创建 Task，不做任何业务处理
        """
        import uuid
        from qywx_ai_bot.services.trace_service import TraceService
        from qywx_ai_bot.db import redis_client
        
        group_name = msg.get('titleList', [''])[0] if msg.get('titleList') else ''
        room_type = msg.get('roomType', 0)
        message_list = msg.get('messageList', [])
        
        logger.info(f"[接收消息列表] robot_id={self.robot_id}, 群名={group_name}, room_type={room_type}, 消息数={len(message_list)}")
        
        # 打印消息内容（用于调试）
        sender_name = 'Unknown'
        for i, sub_msg in enumerate(message_list):
            sender = sub_msg.get('sender', -1)
            name_list = sub_msg.get('nameList', [])
            if name_list:
                sender_name = name_list[0]
            logger.debug(f"  消息[{i}]: sender={sender}, name={sender_name}")
        
        # 创建trace_id用于链路追踪
        trace_id = str(uuid.uuid4())
        
        # 初始化trace到Redis
        try:
            TraceService.create_trace(
                redis_client=redis_client,
                trace_id=trace_id,
                robot_id=self.robot_id,
                group_name=group_name,
                sender_name=sender_name,
                user_message=""  # 稍后在MessageExecutor中更新
            )
        except Exception as e:
            logger.error(f"[Trace] 创建trace失败: {e}")
        
        # 立即创建 Task 交给 Executor 处理（不做去重、不检测 @机器人）
        task = TaskService.create_task(
            robot_id=self.robot_id,
            task_type=TaskType.NEW_MESSAGE,
            params={
                'trace_id': trace_id,  # ← 传递trace_id
                'group_name': group_name,
                'room_type': room_type,
                'message_list': message_list,
                'wrapper_message_id': wrapper_data.get('messageId'),
                'meta': wrapper_data.get('meta'),
            },
            status=TaskStatus.READY
        )
        
        logger.info(f"[Task已创建] task_id={task.id}, trace_id={trace_id}, type={task.task_type}, status={task.status}")
    
    def _handle_robot_log(self, msg: Dict[str, Any]):
        """处理机器人日志（type=301/302）"""
        pass
    
    def _handle_raw_confirm(self, data: Dict[str, Any]):
        """
        处理执行结果确认（socketType=3 RAW_CONFIRM）
        
        APP 执行完任务后通过 uploadCommandResult() 返回执行结果
        包含 errorCode、errorReason、meta 等信息
        """
        import json
        from qywx_ai_bot.services.bot_reply_service import BotReplyService
        
        message_id = data.get('messageId')
        meta_json = data.get('meta')
        
        # 从 list 中提取 ExecCallbackBean
        message_list = data.get('list', [])
        if not message_list:
            logger.warning(f"[执行结果] 无 list 数据: message_id={message_id}")
            return
        
        callback = message_list[0]
        error_code = callback.get('errorCode', 0)
        error_reason = callback.get('errorReason')
        meta_json_from_callback = callback.get('metaJson')
        
        logger.info(f"[执行结果] message_id={message_id}, error_code={error_code}, error_reason={error_reason}")
        
        # 优先使用 callback 中的 metaJson
        target_meta = meta_json_from_callback or meta_json
        
        if target_meta:
            try:
                meta = json.loads(target_meta)
                bot_reply_id = meta.get('bot_reply_id')
                
                if bot_reply_id:
                    # 更新 bot_reply 状态
                    BotReplyService.mark_confirmed_by_id(
                        reply_id=bot_reply_id,
                        error_code=error_code,
                        error_reason=error_reason
                    )
                    logger.info(f"[执行结果] ✅ 已更新 bot_reply: id={bot_reply_id}, error_code={error_code}")
                else:
                    logger.warning(f"[执行结果] meta 中没有 bot_reply_id: {meta}")
            except json.JSONDecodeError as e:
                logger.error(f"[执行结果] 解析 meta 失败: {e}, meta={target_meta}")
        else:
            logger.debug(f"[执行结果] 没有 meta 信息: message_id={message_id}")
    
    def _handle_exec_callback(self, msg: Dict[str, Any]):
        """
        处理 APP 交互通知（type=102 TYPE_CONSOLE_TOAST）
        
        注意：这不是执行结果回调，只是 APP 的交互通知（显示 Toast）
        真正的执行结果通过 socketType=3 (RAW_CONFIRM) 返回
        """
        message_id = msg.get('messageId')
        error_code = msg.get('errorCode', 0)
        error_reason = msg.get('errorReason')
        
        logger.info(f"[交互通知] message_id={message_id}, error_code={error_code}, error_reason={error_reason}")
    
    @classmethod
    def send_command(cls, robot_id: str, command: Dict[str, Any]):
        """
        向指定 robot_id 的 APP 发送指令（类方法）
        """
        import os
        logger.info(f"[send_command] 当前进程 PID: {os.getpid()}")
        logger.info(f"[send_command] connections 对象 ID: {id(cls.connections)}")
        logger.info(f"[send_command] 当前连接数: {len(cls.connections)}")
        logger.info(f"[send_command] 已连接的 robot_id: {list(cls.connections.keys())}")
        logger.info(f"[send_command] 目标 robot_id: {robot_id}")
        
        if robot_id not in cls.connections:
            logger.error(f"[send_command] ❌ Robot {robot_id} 未在连接列表中")
            return False
        
        message = json.dumps(command, ensure_ascii=False)
        message_type = command.get('list', [{}])[0].get('type')
        message_id = command.get('messageId')
        
        logger.info(f"[send_command] 准备发送: type={message_type}, message_id={message_id}")
        logger.info(f"[send_command] 消息长度: {len(message)} 字节")
        
        try:
            cls.connections[robot_id].write_message(message)
            logger.info(f"[send_command] ✅ 指令已发送: robot_id={robot_id}, type={message_type}, message_id={message_id}")
            return True
        except Exception as e:
            logger.error(f"[send_command] ❌ 发送失败: robot_id={robot_id}, error={e}")
            import traceback
            traceback.print_exc()
            return False
    
    @classmethod
    def get_connection_count(cls) -> int:
        """获取当前活跃连接数"""
        return len(cls.connections)

