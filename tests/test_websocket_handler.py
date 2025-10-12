"""测试 WebSocket Handler 创建 Task"""
# -*- coding: utf-8 -*-
import sys
import os
import json

# 添加 src 到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from qywx_ai_bot.services.task_service import TaskService
from qywx_ai_bot.models import TaskType, TaskStatus
from qywx_ai_bot.db import SessionLocal
from sqlalchemy import text


def test_database_connection():
    """测试数据库连接"""
    print("\n=== 测试 1: 数据库连接 ===")
    try:
        with SessionLocal() as session:
            result = session.execute(text("SELECT 1"))
            print(f"[OK] 数据库连接成功: {result.fetchone()}")
            return True
    except Exception as e:
        print(f"[FAIL] 数据库连接失败: {e}")
        return False


def test_create_simple_task():
    """测试创建简单任务"""
    print("\n=== 测试 2: 创建简单任务 ===")
    try:
        task = TaskService.create_task(
            robot_id="test-robot-001",
            task_type=TaskType.NEW_MESSAGE,
            params={'test': 'simple_task'},
            status=TaskStatus.READY
        )
        print(f"[OK] 任务创建成功: id={task.id}, robot_id={task.robot_id}, type={task.task_type}, status={task.status}")
        return task.id
    except Exception as e:
        print(f"[FAIL] 任务创建失败: {e}")
        return None


def test_create_message_task():
    """测试创建消息任务（模拟 Handler 接收到的数据）"""
    print("\n=== 测试 3: 创建消息任务（模拟 WorkTool 数据）===")
    
    # 模拟 Handler 接收到的 type=101 消息
    mock_message = {
        'titleList': ['测试群聊'],
        'roomType': 1,
        'messageList': [
            {
                'sender': 0,  # 其他人
                'textType': 1,  # 文本
                'nameList': ['张三'],
                'itemMessageList': [
                    {'feature': 0, 'text': '14:30'},
                    {'feature': 2, 'text': '@机器人 你好'}
                ]
            },
            {
                'sender': 0,
                'textType': 1,
                'nameList': ['李四'],
                'itemMessageList': [
                    {'feature': 0, 'text': '14:31'},
                    {'feature': 2, 'text': '大家好'}
                ]
            },
            {
                'sender': 1,  # 机器人自己
                'textType': 1,
                'nameList': ['AI助手'],
                'itemMessageList': [
                    {'feature': 0, 'text': '14:32'},
                    {'feature': 2, 'text': '你好！有什么可以帮你的？'}
                ]
            }
        ]
    }
    
    try:
        # 模拟 Handler 的 _handle_receive_message_list() 逻辑
        task = TaskService.create_task(
            robot_id="test-robot-001",
            task_type=TaskType.NEW_MESSAGE,
            params={
                'group_name': mock_message['titleList'][0],
                'room_type': mock_message['roomType'],
                'message_list': mock_message['messageList'],
                'wrapper_message_id': 'test-2025-10-12#22:40:00#abc123',
                'meta': None
            },
            status=TaskStatus.READY
        )
        
        print(f"[OK] 消息任务创建成功:")
        print(f"    - Task ID: {task.id}")
        print(f"    - Robot ID: {task.robot_id}")
        print(f"    - 群名: {task.params['group_name']}")
        print(f"    - 消息数: {len(task.params['message_list'])}")
        print(f"    - 状态: {TaskStatus(task.status).name}")
        
        return task.id
    except Exception as e:
        print(f"[FAIL] 消息任务创建失败: {e}")
        import traceback
        traceback.print_exc()
        return None


def test_query_tasks():
    """测试查询任务"""
    print("\n=== 测试 4: 查询所有 READY 任务 ===")
    try:
        with SessionLocal() as session:
            from qywx_ai_bot.models import Task
            tasks = session.query(Task).filter(
                Task.status == TaskStatus.READY.value
            ).all()
            
            print(f"[OK] 找到 {len(tasks)} 个 READY 任务:")
            for task in tasks:
                print(f"    - ID: {task.id}, Type: {TaskType(task.task_type).name}, Params: {json.dumps(task.params, ensure_ascii=False)[:100]}...")
            
            return len(tasks)
    except Exception as e:
        print(f"[FAIL] 查询任务失败: {e}")
        return 0


def test_get_ready_task():
    """测试获取就绪任务"""
    print("\n=== 测试 5: 获取就绪任务 ===")
    try:
        task = TaskService.get_ready_task()
        if task:
            print(f"[OK] 获取到任务:")
            print(f"    - ID: {task.id}")
            print(f"    - Type: {TaskType(task.task_type).name}")
            print(f"    - Status: {TaskStatus(task.status).name}")
            print(f"    - Priority: {task.priority}")
            return task.id
        else:
            print("[INFO] 没有就绪任务")
            return None
    except Exception as e:
        print(f"[FAIL] 获取任务失败: {e}")
        return None


def test_mark_processing():
    """测试标记任务为处理中"""
    print("\n=== 测试 6: 标记任务为处理中 ===")
    try:
        task = TaskService.get_ready_task()
        if not task:
            print("[SKIP] 没有就绪任务可测试")
            return False
        
        success = TaskService.mark_processing(task.id, TaskStatus.READY)
        if success:
            print(f"[OK] 任务 {task.id} 标记为 PROCESSING 成功")
            return True
        else:
            print(f"[FAIL] 任务 {task.id} 标记失败（可能已被处理）")
            return False
    except Exception as e:
        print(f"[FAIL] 标记任务失败: {e}")
        return False


def cleanup_test_tasks(keep_data=False):
    """清理测试任务"""
    if keep_data:
        print("\n=== 保留测试数据 ===")
        print("[INFO] 测试任务已保留在数据库中")
        return
    
    print("\n=== 清理: 删除测试任务 ===")
    try:
        with SessionLocal() as session:
            from qywx_ai_bot.models import Task
            # 删除所有测试任务
            deleted = session.query(Task).delete()
            session.commit()
            print(f"[OK] 删除了 {deleted} 个测试任务")
    except Exception as e:
        print(f"[FAIL] 清理失败: {e}")


def main(keep_data=False):
    """运行所有测试"""
    print("=" * 60)
    print("WebSocket Handler Task Creation Tests")
    print("=" * 60)
    
    # 运行测试
    results = {}
    
    results['db_connection'] = test_database_connection()
    results['simple_task'] = test_create_simple_task() is not None
    results['message_task'] = test_create_message_task() is not None
    results['query_tasks'] = test_query_tasks() > 0
    results['get_ready_task'] = test_get_ready_task() is not None
    results['mark_processing'] = test_mark_processing()
    
    # 清理（可选）
    cleanup_test_tasks(keep_data=keep_data)
    
    # 汇总
    print("\n" + "=" * 60)
    print("测试结果汇总:")
    print("=" * 60)
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    
    for test_name, result in results.items():
        status = "[PASS]" if result else "[FAIL]"
        print(f"{status} {test_name}")
    
    print(f"\nPassed: {passed}/{total}")
    
    if passed == total:
        print("\n[SUCCESS] All tests passed! Handler can create Task correctly.")
    else:
        print(f"\n[WARNING] {total - passed} tests failed")
    
    return passed == total


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description='Test WebSocket Handler')
    parser.add_argument('--keep', action='store_true', help='保留测试数据不删除')
    args = parser.parse_args()
    
    success = main(keep_data=args.keep)
    sys.exit(0 if success else 1)

