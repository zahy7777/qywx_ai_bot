"""TraceService 消息链路追踪服务"""
import time
from typing import Optional
from loguru import logger


class TraceService:
    """消息处理链路追踪服务（基于Redis）"""
    
    @staticmethod
    def create_trace(redis_client, trace_id: str, robot_id: str, 
                    group_name: str, sender_name: str, user_message: str = ""):
        """
        创建追踪记录
        
        Args:
            redis_client: Redis客户端
            trace_id: 追踪ID (UUID)
            robot_id: 机器人ID
            group_name: 群名称
            sender_name: 发送者
            user_message: 用户消息内容
        """
        try:
            key = f"trace:{trace_id}"
            
            trace_data = {
                'robot_id': robot_id,
                'group_name': group_name,
                'sender_name': sender_name,
                'user_message': user_message[:500] if user_message else "",  # 限制长度
                'start_time': int(time.time() * 1000),  # 毫秒时间戳
                'status': 'processing'
            }
            
            redis_client.hset(key, mapping=trace_data)
            redis_client.expire(key, 3600)  # 1小时过期
            
            logger.debug(f"[Trace] 创建追踪: {trace_id}")
            
        except Exception as e:
            logger.error(f"[Trace] 创建失败: {e}")
    
    @staticmethod
    def update_message_task(redis_client, trace_id: str, task_id: int):
        """更新消息处理任务完成"""
        try:
            key = f"trace:{trace_id}"
            redis_client.hset(key, mapping={
                'message_task_id': task_id,
                'message_end': int(time.time() * 1000)
            })
            logger.debug(f"[Trace] 更新message task: {trace_id}")
        except Exception as e:
            logger.error(f"[Trace] 更新message task失败: {e}")
    
    @staticmethod
    def update_llm_task(redis_client, trace_id: str, task_id: int):
        """更新LLM任务完成"""
        try:
            key = f"trace:{trace_id}"
            redis_client.hset(key, mapping={
                'llm_task_id': task_id,
                'llm_end': int(time.time() * 1000)
            })
            logger.debug(f"[Trace] 更新LLM task: {trace_id}")
        except Exception as e:
            logger.error(f"[Trace] 更新LLM task失败: {e}")
    
    @staticmethod
    def complete_trace(redis_client, trace_id: str, send_task_id: int):
        """
        完成追踪，计算E2E延迟
        
        Args:
            redis_client: Redis客户端
            trace_id: 追踪ID
            send_task_id: 发送任务ID
        """
        try:
            key = f"trace:{trace_id}"
            
            # 获取开始时间
            trace = redis_client.hgetall(key)
            if not trace:
                logger.warning(f"[Trace] 追踪不存在: {trace_id}")
                return
            
            start_time = int(trace.get('start_time', 0))
            end_time = int(time.time() * 1000)
            e2e_latency = end_time - start_time
            
            # 更新trace
            redis_client.hset(key, mapping={
                'send_task_id': send_task_id,
                'send_end': end_time,
                'status': 'completed',
                'e2e_latency': e2e_latency
            })
            
            # 记录到延迟统计ZSet
            redis_client.zadd('metrics:e2e_latency', {trace_id: e2e_latency})
            
            logger.info(f"[Trace] 完成追踪: {trace_id}, E2E延迟: {e2e_latency}ms")
            
        except Exception as e:
            logger.error(f"[Trace] 完成追踪失败: {e}")
    
    @staticmethod
    def fail_trace(redis_client, trace_id: str, error_msg: str):
        """标记追踪失败"""
        try:
            key = f"trace:{trace_id}"
            redis_client.hset(key, mapping={
                'status': 'failed',
                'error_msg': error_msg[:500]
            })
            logger.warning(f"[Trace] 追踪失败: {trace_id}, {error_msg}")
        except Exception as e:
            logger.error(f"[Trace] 标记失败失败: {e}")
    
    @staticmethod
    def get_trace(redis_client, trace_id: str) -> Optional[dict]:
        """获取追踪详情"""
        try:
            key = f"trace:{trace_id}"
            trace = redis_client.hgetall(key)
            return trace if trace else None
        except Exception as e:
            logger.error(f"[Trace] 获取追踪失败: {e}")
            return None

