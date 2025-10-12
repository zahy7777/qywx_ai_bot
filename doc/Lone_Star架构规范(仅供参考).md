# Lone_Star 项目架构规范（仅供参考）

> **文档说明**：本文档基于 Lone_Star 项目架构整理，供后续项目开发参考。  
> **源项目路径**：`E:/PROJECT/lone_star/`  
> **创建日期**：2025-10-12

---

## 目录

- [1. 项目结构规范](#1-项目结构规范)
- [2. 核心架构设计](#2-核心架构设计)
- [3. Task 驱动模式](#3-task-驱动模式)
- [4. Executor 设计模式](#4-executor-设计模式)
- [5. Main Loop 调度机制](#5-main-loop-调度机制)
- [6. Handler 请求处理层](#6-handler-请求处理层)
- [7. Agent/LLM 集成规范](#7-agentllm-集成规范)
- [8. 数据库规范](#8-数据库规范)
- [9. 配置管理规范](#9-配置管理规范)
- [10. 日志规范](#10-日志规范)

---

## 1. 项目结构规范

### 1.1 标准目录结构

```
lone_star/
├── alembic/                          # 数据库迁移脚本
│   ├── env.py                        # Alembic 环境配置
│   └── versions/                     # 迁移版本文件
├── docker/                           # Docker 相关配置
├── src/lone_star/                    # 主代码目录
│   ├── models/                       # 数据模型（ORM）
│   │   ├── enums.py                  # 枚举类型定义
│   │   ├── project.py                # Project 实体
│   │   └── project_task.py           # Task 实体
│   ├── handlers/                     # HTTP 请求处理器
│   │   ├── base_quest_handler.py     # 基础 Handler
│   │   ├── request/                  # 请求 DTO
│   │   └── response/                 # 响应 DTO
│   ├── executor/                     # 业务执行器
│   │   ├── base_executor.py          # 抽象基类
│   │   ├── executor_factory.py       # 执行器工厂
│   │   └── *_executor.py             # 具体执行器
│   ├── scheduler/                    # 任务调度器
│   │   ├── hybird_pool_service.py    # 进程+线程池
│   │   └── task_executor.py          # 主任务轮询器
│   ├── services/                     # 业务逻辑服务
│   │   ├── project_service.py
│   │   └── project_task_service.py
│   ├── agent/                        # LLM Agent 封装
│   │   ├── base_agent.py             # Agent 基类
│   │   └── *_agent.py                # 具体 Agent
│   ├── llm/                          # LLM 客户端
│   │   ├── client.py                 # 客户端实例
│   │   └── factory.py                # 客户端工厂
│   ├── resource/                     # 资源文件
│   │   └── *.jinja                   # Prompt 模板
│   ├── util/                         # 工具类
│   ├── config.py                     # 统一配置管理
│   ├── db.py                         # 数据库连接
│   └── main.py                       # 应用入口
├── tests/                            # 测试代码
├── .env                              # 环境变量
├── pyproject.toml                    # Poetry 依赖管理
└── alembic.ini                       # Alembic 配置
```

**参考文件**：
- 项目根目录：`E:/PROJECT/lone_star/`
- 主代码目录：`E:/PROJECT/lone_star/src/lone_star/`

---

## 2. 核心架构设计

### 2.1 三层架构

Lone_Star 采用 **Handler → Task → Executor** 三层解耦架构：

```
┌─────────────────────────────────────────────────────────┐
│  Handler 层 (请求接收层)                                  │
│  - 接收 HTTP 请求                                        │
│  - 解析请求参数                                          │
│  - 创建 Task 写入数据库                                  │
│  - 立即返回响应                                          │
└──────────────────┬──────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────┐
│  Task 层 (解耦中介)                                       │
│  - 数据库表：project_task                                │
│  - 持久化任务信息                                        │
│  - 维护任务状态                                          │
│  - 解耦 Handler 和 Executor                             │
└──────────────────┬──────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────┐
│  Executor 层 (业务执行层)                                 │
│  - 从数据库读取 Ready 任务                                │
│  - 执行具体业务逻辑                                       │
│  - 更新任务状态                                          │
│  - 可创建新任务（链式调用）                               │
└─────────────────────────────────────────────────────────┘
         ↑
         └─── Main Loop 轮询调度
```

**参考文件**：
- Handler 示例：`E:/PROJECT/lone_star/src/lone_star/handlers/project_handler.py`
- Task Model：`E:/PROJECT/lone_star/src/lone_star/models/project_task.py`
- Executor 示例：`E:/PROJECT/lone_star/src/lone_star/executor/gen_requirement_executor.py`

### 2.2 关键设计原则

1. **异步解耦**：Handler 立即返回，不等待执行完成
2. **持久化**：Task 存储在数据库，重启不丢失
3. **可重试**：任务失败可重试
4. **可追溯**：每个任务有完整的生命周期记录
5. **可扩展**：新增业务只需添加新 Executor

---

## 3. Task 驱动模式

### 3.1 Task 表结构

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/models/project_task.py`

```python
class ProjectTask(Base):
    __tablename__ = "project_task"
    
    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, nullable=False, index=True)
    stage = Column(Integer, server_default='0', nullable=False)     # 任务阶段/类型
    params = Column(JSON, server_default=None, nullable=True)       # 任务参数
    status = Column(Integer, server_default='0', nullable=False, index=True)  # 任务状态
    retry_times = Column(Integer, server_default='0', nullable=False)
    final_result = Column(LONGTEXT, nullable=True)                  # 执行结果
    start_time = Column(TIMESTAMP, nullable=True)
    end_time = Column(TIMESTAMP, nullable=True)
    version = Column(BigInteger, server_default='0', nullable=False)
    priority = Column(Integer, server_default='0', nullable=False)
    create_time = Column(TIMESTAMP, server_default=func.now())
    update_time = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())
```

**关键字段说明**：
- `stage`：任务类型/阶段（对应 TaskStage 枚举）
- `params`：JSON 格式的任务参数
- `status`：任务状态（对应 TaskStatus 枚举）
- `retry_times`：重试次数
- `final_result`：执行结果（可存储 JSON/文本）

### 3.2 Task 状态机

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/models/enums.py`

```python
class TaskStatus(IntEnum):
    WaitInference = -2    # 等待异步推理结果
    Waiting = -1          # 等待前置任务完成
    Ready = 0             # 就绪，可执行
    Processing = 1        # 执行中
    Finished = 2          # 完成
    Failed = 3            # 失败
```

**状态流转图**：

```
  Created
    ↓
Waiting/Ready → Processing → Finished
                    ↓           ↑
                WaitInference ──┘
                    ↓
                  Failed
```

**状态流转规则**：
1. **Waiting → Ready**：前置任务完成后自动激活
2. **Ready → Processing**：Main Loop 拉取并标记为执行中
3. **Processing → WaitInference**：需要等待异步推理
4. **WaitInference → Ready**：推理完成后重新就绪
5. **Processing → Finished/Failed**：执行完成或失败

### 3.3 Task 创建示例

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/services/project_task_service.py`

```python
def create_task(project_id: int, stage: TaskStage, params: dict, 
                status: TaskStatus = TaskStatus.Ready) -> ProjectTask:
    """创建任务"""
    task = ProjectTask(
        project_id=project_id,
        stage=stage.value,
        params=params,
        status=status.value,
        version=_generate_default_version(),  # 时间戳版本号
        priority=0
    )
    
    with SessionLocal() as session:
        session.add(task)
        session.commit()
        session.refresh(task)
    
    return task
```

---

## 4. Executor 设计模式

### 4.1 BaseExecutor 抽象基类

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/executor/base_executor.py`

```python
class BaseExecutor(ABC):
    
    @observe(capture_input=False, capture_output=False)  # Langfuse trace
    async def execute(self, project: Project, project_task: ProjectTask) -> str:
        """执行任务（带重试机制）"""
        retry_times = self.retry_times() - project_task.retry_times
        
        while retry_times >= 0:
            try:
                return await self.do_execute(project, project_task)
            except WaitInferenceEvent as e:
                raise e  # 等待推理，不重试
            except Exception as e:
                logger.exception(f"Execute failed, retry left: {retry_times}")
                project_task.retry_times += 1
                retry_times -= 1
                
                if retry_times < 0:
                    raise e
    
    @abstractmethod
    async def do_execute(self, project: Project, project_task: ProjectTask) -> str:
        """子类实现具体逻辑"""
        pass
    
    def retry_times(self) -> int:
        """可重写重试次数，默认 3 次"""
        return 3
```

**关键特性**：
- ✅ 自动重试机制（默认 3 次）
- ✅ Langfuse Trace 集成
- ✅ 统一异常处理
- ✅ 支持异步推理等待

### 4.2 Executor 实现示例

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/executor/gen_requirement_executor.py`

```python
class GenRequirementExecutor(BaseExecutor):
    
    async def do_execute(self, project: Project, project_task: ProjectTask) -> str:
        """生成需求文档"""
        
        # 1. 解析任务参数
        params = project_task.params
        
        # 2. 调用 Agent
        agent = ProjectRequirementAgent()
        agent_input = ProjectRequirementAgentInput(
            project_name=project.name,
            category=project.category
        )
        agent_output = await agent.invoke(agent_input)
        
        # 3. 处理结果
        if agent_output.hr != HR.S_OK:
            raise Exception(f"Agent failed: {agent_output.err_msg}")
        
        # 4. 保存结果
        result = agent_output.requirement_doc
        
        # 5. 可选：创建下一个任务
        ProjectTaskService.create_task(
            project_id=project.id,
            stage=TaskStage.GenGlobalContext,
            params={"requirement": result},
            status=TaskStatus.Ready
        )
        
        return result
```

### 4.3 ExecutorFactory 工厂模式

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/executor/executor_factory.py`

```python
class ExecutorFactory:
    
    @staticmethod
    def create_executor(stage: TaskStage) -> BaseExecutor:
        """根据任务阶段创建对应的 Executor"""
        mapping = {
            TaskStage.GenRequirement: GenRequirementExecutor(),
            TaskStage.GenGlobalContext: GenGlobalContextExecutor(),
            TaskStage.GenPhase: GenPhaseExecutor(),
            # ... 更多映射
        }
        
        executor = mapping.get(stage)
        if not executor:
            raise ValueError(f"Unknown stage: {stage}")
        
        return executor
```

---

## 5. Main Loop 调度机制

### 5.1 核心轮询逻辑

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/scheduler/task_executor.py`

```python
class TaskExecutor:
    
    @staticmethod
    def start_job():
        """Main Loop 核心逻辑"""
        
        # 1. 从数据库拉取 Ready 任务
        ready_task: ProjectTask = ProjectTaskService().get_ready_task()
        if not ready_task:
            return  # 没有任务，返回
        
        # 2. 标记任务为 Processing（乐观锁）
        update_success = ProjectTaskService.mark_start(ready_task.id, ready_task.status)
        if not update_success:
            return  # 被其他线程抢占，返回
        
        # 3. 获取项目信息
        project: Project = ProjectService.get_by_id(ready_task.project_id)
        project_task: ProjectTask = ProjectTaskService.get_by_id(ready_task.id)
        
        try:
            # 4. 创建对应的 Executor
            base_executor = ExecutorFactory.create_executor(TaskStage(project_task.stage))
            
            # 5. 执行任务
            output = asyncio.run(base_executor.execute(project, project_task))
            
            # 6. 更新任务状态
            project_task.final_result = output
            project_task.status = TaskStatus.Finished
            project_task.end_time = datetime.now()
            
        except WaitInferenceEvent:
            # 等待异步推理
            ProjectTaskService.update_task_status(project_task.id, TaskStatus.WaitInference)
            return
            
        except Exception as ex:
            # 执行失败
            logger.exception({"task_id": project_task.id, "error": str(ex)})
            project_task.status = TaskStatus.Failed
            project_task.end_time = datetime.now()
        
        # 7. 持久化任务结果
        ProjectTaskService().completed_task(project_task)
        
        # 8. 更新项目状态
        ProjectService().update_status(project_task.project_id, project_status)
```

**关键逻辑**：
1. **拉取任务**：`get_ready_task()` 使用 `ORDER BY priority DESC, create_time ASC`
2. **乐观锁**：`mark_start()` 使用 `UPDATE ... WHERE status = old_status`
3. **工厂创建**：根据 `stage` 创建对应 Executor
4. **异步执行**：`asyncio.run()` 执行 Executor
5. **状态更新**：完成后更新任务和项目状态

### 5.2 HybridPoolService 进程+线程池

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/scheduler/hybird_pool_service.py`

```python
class HybridPoolService:
    """混合池服务：多进程 + 多线程"""
    
    @classmethod
    def get_instance(cls, service_name, process_count=1, thread_count=5, interval=3):
        """
        :param service_name:    进程服务名
        :param process_count:   进程数量
        :param thread_count:    每个进程的线程数量
        :param interval:        轮询间隔（秒）
        """
        if service_name not in cls._instances:
            cls._instances[service_name] = cls(service_name, process_count, thread_count, interval)
        return cls._instances[service_name]
    
    def start(self, task_func):
        """启动池，task_func 为任务函数（如 TaskExecutor.start_job）"""
        for i in range(self.process_count):
            worker = ProcessWorker(
                service_name=self.service_name,
                process_id=i,
                task_func=task_func,
                thread_count=self.thread_count,
                interval=self.interval
            )
            worker.start()
            self.workers.append(worker)
```

**ProcessWorker 核心逻辑**：

```python
class ProcessWorker(multiprocessing.Process):
    
    def run(self):
        """进程主循环"""
        self.thread_pool = ThreadPoolExecutor(max_workers=self.max_threads)
        
        while self.running:
            try:
                # 如果线程池队列为空，提交新任务
                if self.thread_pool._work_queue.qsize() <= 0:
                    future = self.thread_pool.submit(self.task_func)
                    future.add_done_callback(self._task_done)
            except Exception as e:
                logger.exception(f"Task submit failed: {e}")
            finally:
                time.sleep(self.interval)  # 轮询间隔
```

**架构优势**：
- **多进程**：利用多核 CPU
- **多线程**：提高单进程并发
- **轮询间隔**：避免空转浪费资源
- **优雅关闭**：支持 worker.stop()

### 5.3 Main 启动流程

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/main.py`

```python
async def start_server():
    # 1. 创建多个任务池
    writing_pool = HybridPoolService.get_instance(
        'writing_pool',
        process_count=1,    # 进程数
        thread_count=5,     # 每进程线程数
        interval=3          # 轮询间隔（秒）
    )
    
    refine_pool = HybridPoolService.get_instance(
        'refine_pool',
        process_count=1,
        thread_count=5,
        interval=3
    )
    
    # 2. 启动任务池（传入轮询函数）
    writing_pool.start(TaskExecutor.start_job)
    refine_pool.start(RefineExecutor.start_job)
    
    # 3. 启动 HTTP 服务器
    app = make_app()
    app.listen(16600)
    
    # 4. 永久运行
    await asyncio.Event().wait()

def main():
    asyncio.run(start_server())
```

**启动流程**：
1. 创建多个独立的任务池（不同业务用不同池）
2. 每个池启动多个进程+线程
3. 同时启动 HTTP 服务器接收请求
4. 进程在后台持续轮询数据库

---

## 6. Handler 请求处理层

### 6.1 BaseRequestHandler

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/handlers/base_quest_handler.py`

```python
class BaseRequestHandler(tornado.web.RequestHandler):
    """基础请求处理器"""
    
    def initialize(self):
        """请求初始化（记录计数等）"""
        request_path = self.request.path
        BaseRequestHandler.request_counts[request_path] += 1
    
    def prepare(self):
        """请求前处理（记录开始时间）"""
        self._start_time = tornado.ioloop.IOLoop.current().time()
    
    def on_finish(self):
        """请求后处理（记录请求日志）"""
        request_time = (tornado.ioloop.IOLoop.current().time() - self._start_time) * 1000
        
        response_info = {
            'type': 'response',
            'request_id': id(self.request),
            'request_time': time.strftime("%Y-%m-%d %H:%M:%S"),
            'request_uri': f"{self.request.method} {self.request.uri}",
            'status_code': self.get_status(),
            'duration': f"{round(request_time, 1)} ms"
        }
        request_logger.info(response_info)
```

### 6.2 Handler 实现示例

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/handlers/project_handler.py`

```python
class ProjectCreateHandler(BaseRequestHandler):
    
    async def post(self):
        """创建项目"""
        try:
            # 1. 解析请求
            data = json.loads(self.request.body)
            request = ProjectCreateRequest(**data)
            
            # 2. 创建项目
            project = ProjectService.create(
                name=request.name,
                category=request.category
            )
            
            # 3. 创建任务
            task = ProjectTaskService.create_task(
                project_id=project.id,
                stage=TaskStage.GenRequirement,
                params={},
                status=TaskStatus.Ready
            )
            
            # 4. 立即返回（不等待执行）
            self.write({
                "code": 0,
                "message": "success",
                "data": {
                    "project_id": project.id,
                    "task_id": task.id
                }
            })
            
        except Exception as e:
            logger.exception("Create project failed")
            self.set_status(500)
            self.write({
                "code": -1,
                "message": str(e)
            })
```

**关键设计**：
- **立即返回**：Handler 不等待任务执行完成
- **请求验证**：使用 Pydantic 模型验证请求参数
- **异常处理**：统一捕获异常并返回错误信息
- **日志记录**：自动记录请求日志

---

## 7. Agent/LLM 集成规范

### 7.1 BaseAgent 设计

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/agent/base_agent.py`

```python
class BaseAgent(ABC):
    """Agent 基类"""
    
    def __init__(self, template_name, llm=OPENAI_CLIENT, model="gpt-4o", **kwargs):
        """
        :param template_name: Jinja2 模板文件名（resource/ 目录下）
        :param llm: LLM 客户端
        :param model: 模型名称
        """
        self.system_template_name = template_name
        self.system_prompt = get_template(template_name, **kwargs)  # 渲染模板
        self.llm_client = llm
        self.model = model
    
    @abstractmethod
    def _build_user_content(self, user_input: BaseAgentInput) -> any:
        """构建用户消息（子类实现）"""
        pass
    
    @abstractmethod
    def _parse_response(self, content: str) -> BaseAgentOutput:
        """解析 LLM 响应（子类实现）"""
        pass
    
    @observe  # Langfuse trace
    async def invoke(self, agent_input: BaseAgentInput) -> BaseAgentOutput:
        """调用 LLM"""
        # 1. 构建消息
        messages = self._build_input_message(agent_input)
        
        # 2. 调用 LLM
        response = await self.llm_client.agenerate([messages])
        raw_content = response.generations[0][0].text
        
        # 3. 解析响应
        agent_output = self._parse_response(raw_content)
        
        # 4. 更新历史（可选）
        self._update_history(user_content, raw_content, agent_input, agent_output)
        
        return agent_output
```

### 7.2 输入/输出模型

```python
class BaseAgentInput(BaseModel):
    """Agent 输入基类"""
    history_messages_in_asc: List[Tuple] = Field(default=[], description="历史消息")
    
    def append_history(self, user_msg: str, ai_msg: str):
        """添加历史消息"""
        self.history_messages_in_asc.append((user_msg, ai_msg))

class BaseAgentOutput(BaseModel):
    """Agent 输出基类"""
    hr: int = Field(default=HR.S_OK)  # 错误码
    err_msg: Optional[str] = None     # 错误信息
```

**错误码规范**：

```python
class HR:
    S_OK = 0x00000000              # 成功
    E_FAILED = 0x80000000          # 失败
    E_INVALID_ARG = 0x80070000     # 参数错误
    E_INVALID_OUT = 0x80060000     # 输出解析错误
    E_LLM_EXCEPTION = 0x80050000   # LLM 异常
```

### 7.3 Prompt 模板管理

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/resource/*.jinja`

**模板示例**（`gen_project_requirement_var.jinja`）：

```jinja
你是一个专业的需求分析师。

项目名称：{{ project_name }}
项目分类：{{ category }}

请根据以上信息，生成详细的需求文档，包括：
1. 项目背景
2. 功能需求
3. 技术要求

输出格式为 JSON：
{
  "requirement_doc": "需求文档内容",
  "key_points": ["关键点1", "关键点2"]
}
```

**模板使用**：

```python
from lone_star.util.template_parser import get_template

# 渲染模板
prompt = get_template("gen_project_requirement_var.jinja", 
                      project_name="智能家居系统",
                      category="计算机")
```

### 7.4 LLM 客户端工厂

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/llm/client.py`

```python
# 预定义客户端实例
OPENAI_CLIENT = LLMFactory.openai_gpt()
ANTHROPIC_CLIENT = LLMFactory.anthropic_gpt()
QWEN_CLIENT = LLMFactory.qwen_openai()

# 使用示例
agent = ProjectRequirementAgent(llm=OPENAI_CLIENT, model="gpt-4o")
```

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/llm/factory.py`

```python
class LLMFactory:
    
    @staticmethod
    def openai_gpt():
        """创建 OpenAI 客户端"""
        return ChatOpenAI(
            api_key=settings.openai_api_key,
            base_url="https://api.openai.com/v1",
            model="gpt-4o"
        )
    
    @staticmethod
    def anthropic_gpt():
        """创建 Anthropic 客户端"""
        return ChatAnthropic(
            api_key=settings.anthropic_api_key,
            base_url=settings.anthropic_base_url,
            model="claude-3-5-sonnet-20241022"
        )
```

---

## 8. 数据库规范

### 8.1 数据库连接

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/db.py`

```python
from sqlalchemy import create_engine, MetaData
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

DATABASE_URL = f"mysql+pymysql://{user}:{pwd}@{host}:{port}/{db}"

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,      # 连接前 ping 检测
    pool_recycle=3600        # 连接回收时间（秒）
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    expire_on_commit=False   # 提交后不过期对象
)

Base = declarative_base()
metadata = MetaData()
```

**使用示例**：

```python
with SessionLocal() as session:
    task = session.query(ProjectTask).filter_by(id=task_id).first()
    task.status = TaskStatus.Finished
    session.commit()
```

### 8.2 Model 定义规范

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/models/project_task.py`

```python
from sqlalchemy import Column, Integer, TIMESTAMP, JSON
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.sql import func

from lone_star.db import Base

class ProjectTask(Base):
    __tablename__ = "project_task"
    
    # 主键
    id = Column(Integer, primary_key=True, index=True)
    
    # 业务字段
    project_id = Column(Integer, nullable=False, index=True)
    stage = Column(Integer, server_default='0', nullable=False)
    status = Column(Integer, server_default='0', nullable=False, index=True)
    
    # JSON 字段
    params = Column(JSON, server_default=None, nullable=True)
    
    # 大文本字段
    final_result = Column(LONGTEXT, nullable=True)
    
    # 时间戳字段
    create_time = Column(TIMESTAMP, server_default=func.now())
    update_time = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())
```

**关键规范**：
- ✅ 使用 `Base` 基类
- ✅ 设置 `__tablename__`
- ✅ 主键设置 `primary_key=True, index=True`
- ✅ 外键/状态字段设置 `index=True`
- ✅ 使用 `server_default` 设置默认值
- ✅ 时间戳使用 `func.now()` 和 `onupdate=func.now()`

### 8.3 Alembic 迁移

**参考文件**：`E:/PROJECT/lone_star/alembic/env.py`

#### 配置 Alembic

```python
# alembic/env.py
import os
import sys

# 添加项目路径
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(__file__)), "src"))

# 动态导入所有 models
def import_all_models(package_name):
    package = importlib.import_module(package_name)
    for _, module_name, _ in pkgutil.walk_packages(package.__path__, package.__name__ + "."):
        importlib.import_module(module_name)

import_all_models('lone_star.models')

# 导入 Base
from lone_star.db import Base
target_metadata = Base.metadata

# 从环境变量读取数据库配置
db_user = os.getenv('LONE_STAR_DB_USER')
db_password = os.getenv('LONE_STAR_DB_PASSWORD')
db_host = os.getenv('LONE_STAR_DB_HOST')
db_port = os.getenv('LONE_STAR_DB_PORT')
db_name = os.getenv('LONE_STAR_DB_NAME')

sqlalchemy_url = f"mysql+pymysql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
config.set_main_option('sqlalchemy.url', sqlalchemy_url)
```

#### 生成迁移脚本

```bash
# 自动生成迁移脚本（需人工检查）
poetry run alembic revision --autogenerate -m "add message table"

# 执行迁移
poetry run alembic upgrade head

# 回滚一个版本
poetry run alembic downgrade -1
```

**参考文件**：`E:/PROJECT/lone_star/alembic.ini`

---

## 9. 配置管理规范

### 9.1 Settings 类设计

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/config.py`

```python
import os
from dotenv import load_dotenv

load_dotenv()  # 加载 .env 文件

class Settings:
    # 数据库配置（必需）
    db_host: str = os.environ['LONE_STAR_DB_HOST']
    db_port: int = os.environ['LONE_STAR_DB_PORT']
    db_user: str = os.environ['LONE_STAR_DB_USER']
    db_password: str = os.environ['LONE_STAR_DB_PASSWORD']
    db_name: str = os.environ['LONE_STAR_DB_NAME']
    
    # LLM 配置（可选，带默认值）
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    
    # 工作配置
    worker_process_count: str = os.getenv("LONE_STAR_WORKER_PROCESS_COUNT", "1")
    worker_thread_count: str = os.getenv("LONE_STAR_WORKER_THREAD_COUNT", "5")
    
    # 工作目录
    work_dir: str = os.getenv("LONE_STAR_WORK_DIR", tempfile.gettempdir())

# 全局配置实例
settings = Settings()
```

**使用示例**：

```python
from lone_star.config import settings

# 使用配置
database_url = f"mysql://{settings.db_user}:{settings.db_password}@{settings.db_host}"
```

### 9.2 .env 文件规范

**参考文件**：`E:/PROJECT/lone_star/.env.example`

```bash
# 数据库配置
LONE_STAR_DB_HOST=localhost
LONE_STAR_DB_PORT=3306
LONE_STAR_DB_USER=root
LONE_STAR_DB_PASSWORD=password
LONE_STAR_DB_NAME=lone_star

# LLM 配置
ANTHROPIC_API_KEY=sk-ant-xxx
ANTHROPIC_BASE_URL=https://api.anthropic.com/v1

OPENAI_API_KEY=sk-xxx

# Langfuse 配置
LANGFUSE_SECRET_KEY=sk-lf-xxx
LANGFUSE_PUBLIC_KEY=pk-lf-xxx
LANGFUSE_HOST=https://langfuse.example.com

# 工作配置
LONE_STAR_WORKER_PROCESS_COUNT=1
LONE_STAR_WORKER_THREAD_COUNT=5
LONE_STAR_WORK_DIR=./tmp
```

**配置规范**：
- ✅ 必需配置使用 `os.environ[]`（缺失会报错）
- ✅ 可选配置使用 `os.getenv(key, default)`
- ✅ 敏感信息不提交到代码库（`.gitignore` 中排除 `.env`）
- ✅ 提供 `.env.example` 作为模板

---

## 10. 日志规范

### 10.1 日志配置

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/util/logger.py`

```python
import logging
from concurrent_log_handler import ConcurrentRotatingFileHandler

def get_logger(name: str) -> logging.Logger:
    """获取 logger 实例"""
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    
    # 文件处理器（支持多进程）
    handler = ConcurrentRotatingFileHandler(
        filename='logs/app.log',
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=10
    )
    
    # 格式化
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    handler.setFormatter(formatter)
    
    logger.addHandler(handler)
    return logger
```

### 10.2 日志使用

```python
from lone_star.util.logger import get_logger

logger = get_logger(__name__)

# 信息日志
logger.info({"event": "task_start", "task_id": task.id})

# 异常日志
try:
    execute_task()
except Exception as e:
    logger.exception({
        "event": "task_failed",
        "task_id": task.id,
        "error": str(e)
    })
```

### 10.3 请求日志

**参考文件**：`E:/PROJECT/lone_star/src/lone_star/handlers/base_quest_handler.py`

```python
request_logger = get_logger('request')

def on_finish(self):
    """自动记录请求日志"""
    response_info = {
        'type': 'response',
        'request_id': id(self.request),
        'request_time': time.strftime("%Y-%m-%d %H:%M:%S"),
        'request_uri': f"{self.request.method} {self.request.uri}",
        'status_code': self.get_status(),
        'duration': f"{round(request_time, 1)} ms"
    }
    request_logger.info(response_info, extra={'request_log': True})
```

---

## 附录：关键文件索引

### 核心架构文件

| 功能 | 文件路径 |
|------|---------|
| 应用入口 | `E:/PROJECT/lone_star/src/lone_star/main.py` |
| 配置管理 | `E:/PROJECT/lone_star/src/lone_star/config.py` |
| 数据库连接 | `E:/PROJECT/lone_star/src/lone_star/db.py` |
| 枚举定义 | `E:/PROJECT/lone_star/src/lone_star/models/enums.py` |

### Executor 相关

| 功能 | 文件路径 |
|------|---------|
| Executor 基类 | `E:/PROJECT/lone_star/src/lone_star/executor/base_executor.py` |
| Executor 工厂 | `E:/PROJECT/lone_star/src/lone_star/executor/executor_factory.py` |
| Executor 示例 | `E:/PROJECT/lone_star/src/lone_star/executor/gen_requirement_executor.py` |

### Scheduler 相关

| 功能 | 文件路径 |
|------|---------|
| 进程+线程池 | `E:/PROJECT/lone_star/src/lone_star/scheduler/hybird_pool_service.py` |
| 主任务轮询器 | `E:/PROJECT/lone_star/src/lone_star/scheduler/task_executor.py` |

### Handler 相关

| 功能 | 文件路径 |
|------|---------|
| Handler 基类 | `E:/PROJECT/lone_star/src/lone_star/handlers/base_quest_handler.py` |
| Handler 示例 | `E:/PROJECT/lone_star/src/lone_star/handlers/project_handler.py` |

### Agent/LLM 相关

| 功能 | 文件路径 |
|------|---------|
| Agent 基类 | `E:/PROJECT/lone_star/src/lone_star/agent/base_agent.py` |
| LLM 客户端 | `E:/PROJECT/lone_star/src/lone_star/llm/client.py` |
| LLM 工厂 | `E:/PROJECT/lone_star/src/lone_star/llm/factory.py` |
| Prompt 模板 | `E:/PROJECT/lone_star/src/lone_star/resource/*.jinja` |

### 数据模型

| 功能 | 文件路径 |
|------|---------|
| Task 模型 | `E:/PROJECT/lone_star/src/lone_star/models/project_task.py` |
| Project 模型 | `E:/PROJECT/lone_star/src/lone_star/models/project.py` |

### Service 层

| 功能 | 文件路径 |
|------|---------|
| Task Service | `E:/PROJECT/lone_star/src/lone_star/services/project_task_service.py` |
| Project Service | `E:/PROJECT/lone_star/src/lone_star/services/project_service.py` |

### 数据库迁移

| 功能 | 文件路径 |
|------|---------|
| Alembic 环境 | `E:/PROJECT/lone_star/alembic/env.py` |
| Alembic 配置 | `E:/PROJECT/lone_star/alembic.ini` |

### 配置文件

| 功能 | 文件路径 |
|------|---------|
| 环境变量示例 | `E:/PROJECT/lone_star/.env.example` |
| Poetry 配置 | `E:/PROJECT/lone_star/pyproject.toml` |
| Docker 配置 | `E:/PROJECT/lone_star/Dockerfile` |

---

## 总结

Lone_Star 采用 **Handler → Task → Executor** 的三层解耦架构，通过 **Main Loop 轮询** 驱动任务执行，具有以下特点：

### ✅ 核心优势

1. **异步解耦**：Handler 立即返回，不阻塞请求
2. **持久化**：任务存储在数据库，重启不丢失
3. **可重试**：任务失败自动重试（默认 3 次）
4. **可扩展**：新增业务只需添加 Executor
5. **可追溯**：Langfuse 集成，完整 Trace
6. **多进程+多线程**：充分利用多核 CPU

### 📦 可复用组件

- `HybridPoolService` - 进程+线程池管理
- `BaseExecutor` - 执行器基类（重试+Trace）
- `BaseAgent` - Agent 基类（Prompt 模板+Langfuse）
- `BaseRequestHandler` - 请求基类（日志+计时）
- Alembic 迁移机制
- 配置管理模式

### 🎯 后续开发建议

1. **复用基础组件**：`HybridPoolService`, `BaseExecutor`, `BaseAgent`
2. **遵循三层架构**：Handler → Task → Executor
3. **使用 Task 驱动**：通过数据库解耦
4. **保持无状态**：Handler 不维护业务状态
5. **统一配置管理**：使用 `.env` + `Settings` 类
6. **规范数据库操作**：使用 SQLAlchemy + Alembic

---

**文档版本**：v1.0  
**最后更新**：2025-10-12  
**源项目**：Lone_Star  
**文档状态**：仅供参考

