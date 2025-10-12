"""WorkTool 相关枚举类型定义"""
from enum import IntEnum


class WorkToolSocketType(IntEnum):
    """WebSocket 包装类型"""
    HEARTBEAT = 0           # 心跳检测
    MESSAGE_CONFIRM = 1     # 消息确认（ACK）
    MESSAGE_LIST = 2        # 消息列表
    RAW_CONFIRM = 3         # 执行指令结果确认


class WorkToolMessageType(IntEnum):
    """WorkTool 消息类型"""
    # ========== 心跳 ==========
    HEART_BEAT = 11
    
    # ========== 消息上报（100+）==========
    TYPE_RECEIVE_MESSAGE_LIST = 101     # 上传消息列表
    TYPE_CONSOLE_TOAST = 102            # 交互通知
    
    # ========== 控制指令（200+）==========
    STOP_AND_GO_HOME = 201              # 停止所有任务并返回首页待命
    LOOP_RECEIVE_NEW_MESSAGE = 202      # 回到首页等待接收新消息
    SEND_MESSAGE = 203                  # 在房间内发送消息
    REPLY_MESSAGE = 204                 # 在房间内指定回复消息
    RELAY_MESSAGE = 205                 # 在房间内转发消息
    INIT_GROUP = 206                    # 创建群
    UPDATE_GROUP = 207                  # 进入群聊并修改群配置
    PUSH_MICRO_DISK_IMAGE = 208         # 推送微盘图片
    PUSH_MICRO_DISK_FILE = 209          # 推送微盘文件
    PUSH_MICROPROGRAM = 210             # 推送小程序
    PUSH_OFFICE = 211                   # 推送腾讯文档
    PASS_ALL_FRIEND_REQUEST = 212       # 通过当前所有好友请求
    ADD_FRIEND_BY_PHONE = 213           # 按手机号添加好友
    SHOW_GROUP_INFO = 214               # 展示群信息
    PUSH_FILE = 218                     # 推送文件(网络图片视频和文件等)
    DISMISS_GROUP = 219                 # 解散群聊
    ADD_FRIEND_BY_GROUP = 220           # 从外部群添加好友
    ADD_NEED_DEAL = 221                 # 添加待办
    CLOCK_IN = 222                      # 打卡
    SWITCH_CORP = 223                   # 切换企业
    PUSH_LINK = 224                     # 推送链接
    MODIFY_GROUP_MEMBER_INFO = 225      # 修改群成员信息
    RECALL_MESSAGE = 226                # 撤回消息
    RELAY_MULTI_MESSAGE = 227           # 批量转发
    RELAY_MERGE_MESSAGE = 228           # 合并转发
    SEND_MULTI_MESSAGE = 229            # 批量发送
    SEND_MERGE_MESSAGE = 230            # 合并发送
    SCAN_QR_CODE = 233                  # 扫一扫
    DELETE_CONTACT = 234                # 删除联系人
    
    # ========== 日志记录（300+）==========
    ROBOT_LOG = 301                     # 机器人普通日志记录
    ROBOT_ERROR_LOG = 302               # 机器人异常日志记录
    ROBOT_CONTROLLER_TEST = 303         # 机器人接口测试
    ROBOT_QUEUE_CLEAR = 304             # 清空客户端指令队列
    
    # ========== 获取数据（500+）==========
    GET_GROUP_INFO = 501                # 获取群信息
    GET_FRIEND_INFO = 502               # 获取好友信息
    GET_MY_INFO = 503                   # 获取我的信息
    GET_GROUP_QRCODE = 504              # 获取群二维码
    GET_RECENT_LIST = 505               # 获取最近聊天列表
    GET_CORP_LIST = 506                 # 获取企业列表
    GET_ALL_FRIEND_INFO = 507           # 获取全部好友信息
    GET_ALL_GROUP_INFO = 508            # 获取全部群信息
    GET_LOCAL_FILE = 509                # 获取本地文件


class WorkToolSenderType(IntEnum):
    """消息发送者类型"""
    OTHER = 0       # 其他人
    ROBOT = 1       # 机器人自己
    SYSTEM = 2      # 系统消息


class WorkToolTextFeature(IntEnum):
    """消息文本特征"""
    HEADER = 0      # 消息头（时间/系统提示）
    CONTENT = 2     # 消息内容

