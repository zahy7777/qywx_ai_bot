"""应用入口"""
import asyncio
import os
import tornado.web
import tornado.ioloop
from loguru import logger

from qywx_ai_bot.config import settings
from qywx_ai_bot.handlers.websocket_handler import WebSocketHandler
from qywx_ai_bot.handlers.metrics_handler import MetricsHandler, TraceHandler
from qywx_ai_bot.scheduler.hybrid_pool_service import HybridPoolService
from qywx_ai_bot.scheduler.task_executor import TaskExecutor
from qywx_ai_bot.services.chat_message_service import ChatMessageService
from qywx_ai_bot.services.redis_service import RedisService
from qywx_ai_bot.db import redis_client


def make_app():
    """创建 Tornado 应用"""
    # 获取static目录的绝对路径
    # __file__ = .../src/qywx_ai_bot/main.py
    # 向上3层到项目根目录
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    static_path = os.path.join(project_root, 'static')
    
    return tornado.web.Application([
        (r"/webserver/wework/([^/]+)", WebSocketHandler),  # WorkTool WebSocket
        (r"/metrics", MetricsHandler),  # 监控指标API
        (r"/trace/([^/]+)", TraceHandler),  # 链路追踪API
        (r"/monitor/(.*)", tornado.web.StaticFileHandler, {
            "path": static_path,
            "default_filename": "monitor.html"
        }),  # 监控页面 (需要路径参数)
    ])


async def init_redis_on_startup():
    """
    程序启动时：从数据库同步消息指纹到 Redis
    
    功能：
    1. 读取所有 (robot_id, group_name) 组合
    2. 每个组合取最近 100 条消息
    3. 批量写入 Redis ZSET
    """
    logger.info("开始初始化 Redis 消息指纹缓存...")
    
    try:
        # 获取所有群聊
        groups = ChatMessageService.get_all_groups()
        logger.info(f"发现 {len(groups)} 个群聊")
        
        # 遍历每个群聊
        for robot_id, group_name in groups:
            # 获取最近 100 条消息
            messages = ChatMessageService.get_recent_messages(
                robot_id=robot_id,
                group_name=group_name,
                limit=100
            )
            
            if messages:
                # 准备指纹列表 [(fingerprint, timestamp), ...]
                fingerprints = [
                    (msg.fingerprint, int(msg.create_time.timestamp()))
                    for msg in messages
                ]
                
                # 批量写入 Redis
                RedisService.init_group_cache(
                    redis_client=redis_client,
                    robot_id=robot_id,
                    group_name=group_name,
                    fingerprints=fingerprints
                )
        
        logger.info(f"✅ Redis 初始化完成：{len(groups)} 个群聊")
        
    except Exception as e:
        logger.error(f"❌ Redis 初始化失败: {e}")
        raise


async def start_server():
    """启动服务器"""
    logger.info("Starting QYWX AI Bot...")
    
    # 1. 初始化 Redis 消息指纹缓存
    await init_redis_on_startup()
    
    # 2. 创建任务池
    task_pool = HybridPoolService.get_instance(
        'task_pool',
        process_count=settings.worker_process_count,
        thread_count=settings.worker_thread_count,
        interval=settings.polling_interval
    )
    
    # 3. 启动任务池
    task_pool.start(TaskExecutor.start_job)
    logger.info("✅ 任务池已启动")
    
    # 4. 启动 WebSocket 服务器
    app = make_app()
    app.listen(settings.websocket_port)
    logger.info(f"WebSocket server listening on port {settings.websocket_port}")
    
    # 5. 永久运行
    await asyncio.Event().wait()


def main():
    """主函数"""
    try:
        asyncio.run(start_server())
    except KeyboardInterrupt:
        logger.info("Shutting down...")


if __name__ == "__main__":
    main()

