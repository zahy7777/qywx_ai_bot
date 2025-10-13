"""SendExecutor 发送消息执行器"""
import json
from qywx_ai_bot.executor.base_executor import BaseExecutor
from qywx_ai_bot.models import Task
from qywx_ai_bot.utils.worktool_sender import WorkToolSender
from qywx_ai_bot.services.bot_reply_service import BotReplyService
from loguru import logger


class SendExecutor(BaseExecutor):
    """发送消息执行器"""
    
    async def do_execute(self, task: Task) -> str:
        """发送消息到 APP"""
        logger.info(f"SendExecutor: Processing task {task.id}")
        
        # 1. 提取参数
        group_name = task.params.get('group_name', '')
        content = task.params.get('content', '')
        at = task.params.get('at')
        reply_to_message_id = task.params.get('reply_to_message_id')
        llm_task_id = task.params.get('llm_task_id')
        
        logger.info(f"SendExecutor: group={group_name}, at={at}, reply_to_message_id={reply_to_message_id}")
        logger.info(f"SendExecutor: content={content[:50]}...")
        
        # 2. 创建 bot_reply 记录（status=pending）
        reply = BotReplyService.create(
            robot_id=task.robot_id,
            group_name=group_name,
            reply_to_message_id=reply_to_message_id,
            content=content,
            llm_task_id=llm_task_id,
            send_task_id=task.id,
            at_user=at
        )
        
        logger.info(f"SendExecutor: 创建 bot_reply 记录: reply_id={reply.id}")
        
        # 3. 构建 meta（携带 bot_reply_id 用于回调追踪）
        meta = json.dumps({"bot_reply_id": reply.id, "task_id": task.id})
        
        # 4. 发送消息
        try:
            message_id = WorkToolSender.send_message(
                robot_id=task.robot_id,
                group_name=group_name,
                content=content,
                at=at,
                meta=meta
            )
            
            # 5. 标记为已发送
            BotReplyService.mark_sent(reply.id, message_id)
            
            # 6. 完成trace
            trace_id = task.params.get('trace_id')
            if trace_id:
                try:
                    from qywx_ai_bot.services.trace_service import TraceService
                    from qywx_ai_bot.db import redis_client
                    from qywx_ai_bot.services.metrics_service import MetricsService
                    
                    TraceService.complete_trace(redis_client, trace_id, task.id)
                    
                    # 记录任务完成（用于TPS统计）
                    MetricsService.record_task_completion(redis_client, task.id)
                except Exception as e:
                    logger.error(f"[Trace] 完成trace失败: {e}")
            
            logger.info(f"SendExecutor: ✅ 消息已发送: reply_id={reply.id}, message_id={message_id}")
            return f"消息已发送: reply_id={reply.id}, message_id={message_id}"
            
        except Exception as e:
            # 6. 发送失败，标记为失败
            error_msg = str(e)
            BotReplyService.mark_failed(reply.id, error_msg)
            logger.error(f"SendExecutor: ❌ 发送失败: reply_id={reply.id}, error={error_msg}")
            raise

