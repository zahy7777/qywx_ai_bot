"""MetricsService 监控指标服务"""
import time
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
from loguru import logger
from sqlalchemy import func, text

from qywx_ai_bot.models import Task, TaskStatus
from qywx_ai_bot.db import SessionLocal


class MetricsService:
    """监控指标服务"""
    
    @staticmethod
    def get_pending_tasks() -> int:
        """获取堆积任务数"""
        try:
            with SessionLocal() as session:
                count = session.query(Task).filter(
                    Task.status == TaskStatus.READY.value
                ).count()
                return count
        except Exception as e:
            logger.error(f"[Metrics] 获取堆积任务数失败: {e}")
            return 0
    
    @staticmethod
    def get_oldest_task_age() -> int:
        """获取最老任务等待时间（秒）"""
        try:
            with SessionLocal() as session:
                oldest = session.query(Task).filter(
                    Task.status == TaskStatus.READY.value
                ).order_by(Task.create_time.asc()).first()
                
                if oldest:
                    age = (datetime.now() - oldest.create_time).total_seconds()
                    return int(age)
                return 0
        except Exception as e:
            logger.error(f"[Metrics] 获取最老任务等待时间失败: {e}")
            return 0
    
    @staticmethod
    def get_task_stats(minutes: int = 60) -> Dict[str, Dict[str, Any]]:
        """
        获取任务统计（最近N分钟）
        
        Returns:
            {
                'NEW_MESSAGE': {'count': 100, 'avg_ms': 150, 'success_rate': 99.5},
                'LLM_REQUEST': {'count': 80, 'avg_ms': 4500, 'success_rate': 98.0},
                ...
            }
        """
        try:
            with SessionLocal() as session:
                cutoff = datetime.now() - timedelta(minutes=minutes)
                
                # 按任务类型和状态统计
                stats = session.query(
                    Task.task_type,
                    Task.status,
                    func.count(Task.id).label('count'),
                    func.avg(
                        func.timestampdiff(text('SECOND'), Task.create_time, Task.update_time)
                    ).label('avg_seconds')
                ).filter(
                    Task.create_time >= cutoff
                ).group_by(Task.task_type, Task.status).all()
                
                # 组织数据
                result = {}
                task_type_names = {1: 'NEW_MESSAGE', 2: 'LLM_REQUEST', 3: 'SEND_MESSAGE'}
                
                for row in stats:
                    task_type_str = task_type_names.get(row.task_type, f'TYPE_{row.task_type}')
                    
                    if task_type_str not in result:
                        result[task_type_str] = {
                            'count': 0,
                            'finished': 0,
                            'failed': 0,
                            'avg_ms': 0,
                            'success_rate': 0
                        }
                    
                    result[task_type_str]['count'] += row.count
                    
                    if row.status == TaskStatus.FINISHED.value:
                        result[task_type_str]['finished'] = row.count
                        result[task_type_str]['avg_ms'] = int((row.avg_seconds or 0) * 1000)
                    elif row.status == TaskStatus.FAILED.value:
                        result[task_type_str]['failed'] = row.count
                
                # 计算成功率
                for task_type in result:
                    total = result[task_type]['finished'] + result[task_type]['failed']
                    if total > 0:
                        result[task_type]['success_rate'] = round(
                            (result[task_type]['finished'] / total) * 100, 2
                        )
                
                return result
                
        except Exception as e:
            logger.error(f"[Metrics] 获取任务统计失败: {e}")
            return {}
    
    @staticmethod
    def calculate_tps(redis_client, window_seconds: int = 60) -> int:
        """
        计算TPS（最近N秒）
        
        从Redis ZSet中统计最近完成的任务数
        """
        try:
            now = time.time() * 1000
            start_time = now - (window_seconds * 1000)
            
            count = redis_client.zcount('metrics:completed_tasks', start_time, now)
            return count
            
        except Exception as e:
            logger.error(f"[Metrics] 计算TPS失败: {e}")
            return 0
    
    @staticmethod
    def record_task_completion(redis_client, task_id: int):
        """记录任务完成（用于TPS统计）"""
        try:
            timestamp = time.time() * 1000
            redis_client.zadd('metrics:completed_tasks', {f'task:{task_id}': timestamp})
            
            # 清理1小时前的数据
            one_hour_ago = timestamp - (3600 * 1000)
            redis_client.zremrangebyscore('metrics:completed_tasks', 0, one_hour_ago)
            
        except Exception as e:
            logger.error(f"[Metrics] 记录任务完成失败: {e}")
    
    @staticmethod
    def collect_and_publish(redis_client, scheduler_instance=None):
        """
        收集所有指标并发布到Redis
        
        Args:
            redis_client: Redis客户端
            scheduler_instance: 调度器实例（可选）
        """
        try:
            # 1. 数据库指标
            pending_tasks = MetricsService.get_pending_tasks()
            oldest_task_age = MetricsService.get_oldest_task_age()
            task_stats = MetricsService.get_task_stats(minutes=60)
            
            # 2. TPS
            tps_1min = MetricsService.calculate_tps(redis_client, window_seconds=60)
            
            # 3. 调度器指标
            thread_utilization = 0
            queue_size = 0
            
            if scheduler_instance and hasattr(scheduler_instance, 'thread_pool'):
                try:
                    queue_size = scheduler_instance.thread_pool._work_queue.qsize()
                    busy_threads = scheduler_instance.thread_count - queue_size
                    thread_utilization = round((busy_threads / scheduler_instance.thread_count) * 100, 2)
                except:
                    pass
            
            # 4. 发布到Redis（TTL 60秒）
            pipe = redis_client.pipeline()
            pipe.set('metrics:pending_tasks', pending_tasks, ex=60)
            pipe.set('metrics:oldest_task_age', oldest_task_age, ex=60)
            pipe.set('metrics:thread_utilization', thread_utilization, ex=60)
            pipe.set('metrics:queue_size', queue_size, ex=60)
            pipe.set('metrics:tps_1min', tps_1min, ex=60)
            
            # 任务统计（JSON格式）
            import json
            pipe.set('metrics:task_stats', json.dumps(task_stats), ex=60)
            
            pipe.execute()
            
            logger.debug(f"[Metrics] 指标已发布: pending={pending_tasks}, tps={tps_1min}, util={thread_utilization}%")
            
        except Exception as e:
            logger.error(f"[Metrics] 收集并发布指标失败: {e}")
    
    @staticmethod
    def get_current_metrics(redis_client) -> Dict[str, Any]:
        """
        从Redis获取当前指标
        
        Returns:
            {
                'pending_tasks': 23,
                'oldest_task_age': 5,
                'thread_utilization': 78.5,
                'queue_size': 3,
                'tps_1min': 85,
                'task_stats': {...},
                'timestamp': 1697234567890
            }
        """
        try:
            import json
            
            metrics = {
                'pending_tasks': int(redis_client.get('metrics:pending_tasks') or 0),
                'oldest_task_age': int(redis_client.get('metrics:oldest_task_age') or 0),
                'thread_utilization': float(redis_client.get('metrics:thread_utilization') or 0),
                'queue_size': int(redis_client.get('metrics:queue_size') or 0),
                'tps_1min': int(redis_client.get('metrics:tps_1min') or 0),
                'task_stats': {},
                'timestamp': int(time.time() * 1000)
            }
            
            # 解析task_stats
            task_stats_str = redis_client.get('metrics:task_stats')
            if task_stats_str:
                metrics['task_stats'] = json.loads(task_stats_str)
            
            return metrics
            
        except Exception as e:
            logger.error(f"[Metrics] 获取当前指标失败: {e}")
            return {
                'pending_tasks': 0,
                'oldest_task_age': 0,
                'thread_utilization': 0,
                'queue_size': 0,
                'tps_1min': 0,
                'task_stats': {},
                'timestamp': int(time.time() * 1000),
                'error': str(e)
            }

