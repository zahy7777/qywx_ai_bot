"""应用入口"""
import asyncio
import tornado.web
import tornado.ioloop
from loguru import logger

from qywx_ai_bot.config import settings
from qywx_ai_bot.handlers.websocket_handler import WebSocketHandler
from qywx_ai_bot.scheduler.hybrid_pool_service import HybridPoolService
from qywx_ai_bot.scheduler.task_executor import TaskExecutor


def make_app():
    """创建 Tornado 应用"""
    return tornado.web.Application([
        (r"/webserver/wework/([^/]+)", WebSocketHandler),  # WorkTool 路径格式，捕获 robotId
    ])


async def start_server():
    """启动服务器"""
    logger.info("Starting QYWX AI Bot...")
    
    # TODO: 暂时禁用任务池，先测试 WebSocket Handler
    # 1. 创建任务池
    # task_pool = HybridPoolService.get_instance(
    #     'task_pool',
    #     process_count=settings.worker_process_count,
    #     thread_count=settings.worker_thread_count,
    #     interval=settings.polling_interval
    # )
    
    # 2. 启动任务池
    # task_pool.start(TaskExecutor.start_job)
    # logger.info("Task pool started")
    
    # 3. 启动 WebSocket 服务器
    app = make_app()
    app.listen(settings.websocket_port)
    logger.info(f"WebSocket server listening on port {settings.websocket_port}")
    
    # 4. 永久运行
    await asyncio.Event().wait()


def main():
    """主函数"""
    try:
        asyncio.run(start_server())
    except KeyboardInterrupt:
        logger.info("Shutting down...")


if __name__ == "__main__":
    main()

