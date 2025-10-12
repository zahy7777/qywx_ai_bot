"""基础 Handler"""
import tornado.web
from loguru import logger


class BaseRequestHandler(tornado.web.RequestHandler):
    """基础请求处理器"""
    
    def prepare(self):
        """请求前处理"""
        # TODO: 记录请求信息
        pass
    
    def on_finish(self):
        """请求后处理"""
        # TODO: 记录响应信息
        pass
    
    def write_error(self, status_code: int, **kwargs):
        """错误处理"""
        # TODO: 统一错误响应格式
        self.write({"code": -1, "message": "Internal Error"})

