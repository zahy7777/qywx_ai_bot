"""枚举类型定义"""
from enum import IntEnum


class TaskType(IntEnum):
    """任务类型"""
    NEW_MESSAGE = 1      # 新消息处理
    LLM_REQUEST = 2      # LLM 请求
    SEND_MESSAGE = 3     # 发送消息


class TaskStatus(IntEnum):
    """任务状态"""
    READY = 0           # 就绪
    PROCESSING = 1      # 执行中
    FINISHED = 2        # 完成
    FAILED = 3          # 失败


class RoomType(IntEnum):
    """房间类型"""
    EXTERNAL_GROUP = 1      # 外部群
    EXTERNAL_CONTACT = 2    # 外部联系人
    INTERNAL_GROUP = 3      # 内部群
    INTERNAL_CONTACT = 4    # 内部联系人


class TextType(IntEnum):
    """消息类型"""
    PLAIN = 1       # 文本
    IMAGE = 2       # 图片
    VOICE = 3       # 语音
    CARD = 4        # 名片
    VIDEO = 5       # 视频
    LOCATION = 6    # 定位
    MICROPROGRAM = 7  # 小程序
    LINK = 8        # 链接
    FILE = 9        # 文件

