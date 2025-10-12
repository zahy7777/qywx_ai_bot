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
    """混合池服务"""
    
    _instances = {}
    
    def __init__(self, service_name: str, process_count: int = 1, 
                 thread_count: int = 5, interval: int = 3):
        self.service_name = service_name
        self.process_count = process_count
        self.thread_count = thread_count
        self.interval = interval
        self.workers = []
    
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
        logger.info(f"Starting {self.service_name} with {self.process_count} processes")
        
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
    
    def stop(self):
        """停止池"""
        logger.info(f"Stopping {self.service_name}")
        for worker in self.workers:
            worker.stop()
            worker.join()  # 等待进程真正结束
        self.workers = []
        logger.info("所有进程已停止")

