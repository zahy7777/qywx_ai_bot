"""HybridPoolService 混合池服务（多进程+多线程）"""
import gc
import time
import multiprocessing
from concurrent.futures import ThreadPoolExecutor
from loguru import logger


class ProcessWorker(multiprocessing.Process):
    """进程工作器"""
    
    def __init__(self, service_name: str, process_id: int, task_func, 
                 thread_count: int, interval: int):
        super().__init__()
        self.service_name = service_name
        self.process_id = process_id
        self.task_func = task_func
        self.max_threads = thread_count
        self.interval = interval
        self.running = True
        self.process_name = f"{service_name}-P{process_id}"
        self.executed_count = 0
    
    def run(self):
        """进程主循环"""
        logger.info(f"进程启动: {self.process_name}")
        
        # 创建线程池
        self.thread_pool = ThreadPoolExecutor(
            max_workers=self.max_threads,
            thread_name_prefix=f"{self.process_name}-T"
        )
        
        try:
            self._run_tasks()
        finally:
            self.thread_pool.shutdown(wait=True)
            logger.info(f"进程关闭: {self.process_name}")
    
    def _run_tasks(self):
        """执行任务循环"""
        while self.running:
            try:
                # 只在队列空时提交新任务（避免堆积）
                if self.thread_pool._work_queue.qsize() <= 0:
                    future = self.thread_pool.submit(self.task_func)
                    future.add_done_callback(self._task_done)
            except Exception as e:
                logger.exception(f"任务提交异常 [{self.process_name}]: {e}")
            finally:
                time.sleep(self.interval)
    
    def _task_done(self, future):
        """任务完成回调"""
        self.executed_count += 1
        # 每 100 次执行触发一次 GC
        if self.executed_count > 100:
            self.executed_count = 0
            gc.collect()
    
    def stop(self):
        """停止进程"""
        self.running = False


class HybridPoolService:
    """混合池服务（支持纯线程模式和混合模式）"""
    
    _instances = {}
    
    def __init__(self, service_name: str, process_count: int = 1, 
                 thread_count: int = 5, interval: int = 3):
        self.service_name = service_name
        self.process_count = process_count
        self.thread_count = thread_count
        self.interval = interval
        self.workers = []
        self.thread_pool = None  # 纯线程模式的线程池
    
    @classmethod
    def get_instance(cls, service_name: str, process_count: int = 1,
                    thread_count: int = 5, interval: int = 3):
        """获取单例"""
        if service_name not in cls._instances:
            cls._instances[service_name] = cls(
                service_name, process_count, thread_count, interval
            )
        return cls._instances[service_name]
    
    def start(self, task_func):
        """启动池"""
        if self.process_count == 0:
            # 纯线程模式：在主进程创建线程池
            logger.info(f"Starting {self.service_name} with pure thread pool ({self.thread_count} threads)")
            self._start_thread_pool(task_func)
        else:
            # 混合模式：启动多个进程，每个进程有线程池
            logger.info(f"Starting {self.service_name} with {self.process_count} processes")
            self._start_process_pool(task_func)
    
    def _start_thread_pool(self, task_func):
        """启动纯线程池（批量调度优化版）"""
        self.thread_pool = ThreadPoolExecutor(
            max_workers=self.thread_count,
            thread_name_prefix=f"{self.service_name}-T"
        )
        self.running = True
        self.executed_count = 0
        
        # 获取配置
        from qywx_ai_bot.config import settings
        max_batch_size = settings.max_batch_size
        
        logger.info(f"✅ 批量调度器配置: 线程数={self.thread_count}, 轮询间隔={self.interval}秒, 批量大小={max_batch_size}")
        
        # 启动批量调度循环
        import threading
        def _run_batch_loop():
            """批量调度循环"""
            while self.running:
                try:
                    # 计算可用线程数
                    queue_size = self.thread_pool._work_queue.qsize()
                    available = max(0, self.thread_count - queue_size)
                    
                    if available > 0:
                        # 批量获取任务
                        from qywx_ai_bot.scheduler.task_executor import TaskExecutor
                        tasks = TaskExecutor.start_job_batch(
                            available_threads=available,
                            max_batch_size=max_batch_size
                        )
                        
                        # 分发到线程池
                        if tasks:
                            for task in tasks:
                                future = self.thread_pool.submit(
                                    TaskExecutor.execute_single_task,
                                    task
                                )
                                future.add_done_callback(self._task_done)
                            
                            logger.debug(f"[调度器] 分发 {len(tasks)} 个任务到线程池 (可用线程={available})")
                    else:
                        logger.debug(f"[调度器] 线程池繁忙，跳过本次轮询 (队列大小={queue_size})")
                
                except Exception as e:
                    logger.exception(f"批量调度循环异常: {e}")
                finally:
                    time.sleep(self.interval)
        
        # 在单独的线程中运行循环，不阻塞主线程
        self.loop_thread = threading.Thread(
            target=_run_batch_loop,
            name=f"{self.service_name}-BatchScheduler",
            daemon=True
        )
        self.loop_thread.start()
        logger.info(f"✅ 批量调度器已启动")
        
        # 启动监控采集器
        self._start_metrics_collector()
    
    def _start_process_pool(self, task_func):
        """启动多进程池"""
        for i in range(self.process_count):
            worker = ProcessWorker(
                service_name=self.service_name,
                process_id=i,
                task_func=task_func,
                thread_count=self.thread_count,
                interval=self.interval
            )
            worker.start()
            
            # 多进程启动时添加延迟，避免并发冲突
            if self.process_count > 1 and i < self.process_count - 1:
                time.sleep(min(1.0, self.interval / self.process_count))
            
            self.workers.append(worker)
    
    def _start_metrics_collector(self):
        """启动监控指标采集器"""
        import threading
        from qywx_ai_bot.db import redis_client
        from qywx_ai_bot.services.metrics_service import MetricsService
        
        def _metrics_loop():
            """监控采集循环"""
            import time
            logger.info("[监控采集器] 已启动，每10秒采集一次")
            
            while self.running:
                try:
                    # 收集并发布指标
                    MetricsService.collect_and_publish(
                        redis_client=redis_client,
                        scheduler_instance=self
                    )
                except Exception as e:
                    logger.error(f"[监控采集器] 采集失败: {e}")
                
                time.sleep(10)  # 每10秒采集一次
        
        # 启动监控线程
        self.metrics_thread = threading.Thread(
            target=_metrics_loop,
            name=f"{self.service_name}-Metrics",
            daemon=True
        )
        self.metrics_thread.start()
    
    def _task_done(self, future):
        """任务完成回调"""
        self.executed_count += 1
        # 每 100 次执行触发一次 GC
        if self.executed_count > 100:
            self.executed_count = 0
            gc.collect()
    
    def stop(self):
        """停止池"""
        logger.info(f"Stopping {self.service_name}")
        
        if self.thread_pool:
            # 纯线程模式：停止线程池
            self.running = False
            self.thread_pool.shutdown(wait=True)
            logger.info("线程池已停止")
        else:
            # 混合模式：停止所有进程
            for worker in self.workers:
                worker.stop()
                worker.join()  # 等待进程真正结束
            self.workers = []
            logger.info("所有进程已停止")

