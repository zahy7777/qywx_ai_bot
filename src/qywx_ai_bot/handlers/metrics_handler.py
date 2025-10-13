"""MetricsHandler HTTP API"""
import json
import tornado.web
from loguru import logger

from qywx_ai_bot.db import redis_client
from qywx_ai_bot.services.metrics_service import MetricsService
from qywx_ai_bot.services.trace_service import TraceService


class MetricsHandler(tornado.web.RequestHandler):
    """监控指标API Handler"""
    
    def set_default_headers(self):
        """设置CORS头"""
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")
    
    def options(self):
        """处理OPTIONS请求"""
        self.set_status(204)
        self.finish()
    
    def get(self):
        """
        GET /metrics
        
        返回实时监控指标JSON
        """
        try:
            metrics = MetricsService.get_current_metrics(redis_client)
            
            # 添加健康状态
            metrics['health_status'] = self._calculate_health_status(metrics)
            
            self.set_header("Content-Type", "application/json")
            self.write(json.dumps(metrics, ensure_ascii=False, indent=2))
            
        except Exception as e:
            logger.error(f"[MetricsHandler] 获取指标失败: {e}")
            self.set_status(500)
            self.write({
                'error': str(e),
                'message': '获取监控指标失败'
            })
    
    def _calculate_health_status(self, metrics: dict) -> str:
        """
        计算健康状态
        
        Returns:
            'healthy' | 'warning' | 'critical'
        """
        pending = metrics.get('pending_tasks', 0)
        age = metrics.get('oldest_task_age', 0)
        util = metrics.get('thread_utilization', 0)
        
        # 危险状态
        if pending > 50 or age > 10 or util > 95:
            return 'critical'
        
        # 警告状态
        if pending > 10 or age > 3 or util > 85:
            return 'warning'
        
        # 正常状态
        return 'healthy'


class TraceHandler(tornado.web.RequestHandler):
    """链路追踪API Handler"""
    
    def set_default_headers(self):
        """设置CORS头"""
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")
    
    def options(self, trace_id=None):
        """处理OPTIONS请求"""
        self.set_status(204)
        self.finish()
    
    def get(self, trace_id):
        """
        GET /trace/{trace_id}
        
        获取特定trace详情
        """
        try:
            trace = TraceService.get_trace(redis_client, trace_id)
            
            if trace:
                self.set_header("Content-Type", "application/json")
                self.write(json.dumps(trace, ensure_ascii=False, indent=2))
            else:
                self.set_status(404)
                self.write({
                    'error': 'Trace not found',
                    'trace_id': trace_id
                })
                
        except Exception as e:
            logger.error(f"[TraceHandler] 获取trace失败: {e}")
            self.set_status(500)
            self.write({
                'error': str(e),
                'message': '获取追踪信息失败'
            })

