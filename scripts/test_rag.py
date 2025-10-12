"""RAG 功能测试脚本

测试知识检索和ChatAgent集成
"""
import asyncio
import sys
import os

# 添加src到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from qywx_ai_bot.retriever.knowledge_retriever import KnowledgeRetriever
from qywx_ai_bot.agent import ChatAgent, ChatAgentInput
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()


async def test_retriever():
    """测试知识检索器"""
    print("=" * 60)
    print("测试1: 知识检索器")
    print("=" * 60)
    
    retriever = KnowledgeRetriever()
    
    test_queries = [
        "如何提交论文？",
        "学生账号怎么创建？",
        "毕业审核流程是什么？"
    ]
    
    for i, query in enumerate(test_queries, 1):
        print(f"\n[查询{i}] {query}")
        print("-" * 50)
        
        try:
            results = await retriever.search(query, top_k=3)
            
            if not results:
                print("  [结果] 未找到相关知识")
            else:
                print(f"  [结果] 找到 {len(results)} 条相关知识\n")
                for j, r in enumerate(results, 1):
                    print(f"  【{j}】{r['title']}")
                    print(f"      来源: {r['source_type']} - {r['source_file']}")
                    print(f"      相关度: {r['score']:.4f}")
                    print(f"      内容预览: {r['content'][:100]}...")
                    print()
        except Exception as e:
            print(f"  [ERROR] 检索失败: {e}")
    
    await retriever.close()
    print("\n" + "=" * 60)


async def test_chat_agent():
    """测试ChatAgent（含RAG）"""
    print("\n" + "=" * 60)
    print("测试2: ChatAgent RAG集成")
    print("=" * 60)
    
    retriever = KnowledgeRetriever()
    agent = ChatAgent(retriever=retriever)
    
    test_messages = [
        ("测试群", "张三", "论文提交的流程是什么？"),
        ("测试群", "李四", "如何查看毕业进度？"),
        ("测试群", "王五", "学生怎么绑定导师？")
    ]
    
    for i, (group, sender, msg) in enumerate(test_messages, 1):
        print(f"\n[对话{i}]")
        print(f"  群名: {group}")
        print(f"  发言人: {sender}")
        print(f"  消息: {msg}")
        print("-" * 50)
        
        try:
            agent_input = ChatAgentInput(
                group_name=group,
                sender_name=sender,
                user_message=msg
            )
            
            output = await agent.async_process(agent_input)
            
            if output.hr == 0:  # S_OK (hr is already an int)
                print(f"  [回复]\n{output.reply}\n")
            else:
                print(f"  [ERROR] {output.err_msg}")
        except Exception as e:
            print(f"  [ERROR] 处理失败: {e}")
            import traceback
            traceback.print_exc()
    
    await retriever.close()
    print("\n" + "=" * 60)


async def main():
    """主函数"""
    print("\n")
    print("╔" + "═" * 58 + "╗")
    print("║" + " " * 18 + "RAG 功能测试" + " " * 28 + "║")
    print("╚" + "═" * 58 + "╝")
    print()
    
    # 测试1: 纯检索
    await test_retriever()
    
    # 测试2: ChatAgent集成
    await test_chat_agent()
    
    print("\n" + "=" * 60)
    print("[SUCCESS] 所有测试完成！")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    asyncio.run(main())

