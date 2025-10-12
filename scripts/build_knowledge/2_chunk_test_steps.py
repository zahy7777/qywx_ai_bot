"""Test Steps 测试用例切分脚本

按 segment 字段切分测试用例
"""
import os
from pathlib import Path
import json
import yaml


def chunk_test_steps_by_segment(yaml_file):
    """按 segment 切分测试用例"""
    with open(yaml_file, 'r', encoding='utf-8') as f:
        data = yaml.safe_load(f)
    
    if not data:
        return []
    
    chunks = []
    test_plan = data.get('test_plan', '')
    
    for segment in data.get('segments', []):
        # 构建内容
        content = f"# 测试场景: {segment['segment']}\n\n"
        
        if segment.get('description'):
            content += f"## 描述\n{segment['description']}\n\n"
        
        content += "## 测试步骤\n\n"
        for i, step in enumerate(segment.get('steps', []), 1):
            content += f"### 步骤 {i}\n"
            content += f"**操作**: {step.get('action', '')}\n\n"
            content += f"**预期结果**: {step.get('result', '')}\n\n"
            if step.get('test_data'):
                content += f"**测试数据**: {step.get('test_data')}\n\n"
        
        # 创建chunk
        try:
            rel_path = yaml_file.relative_to(Path.cwd())
        except:
            rel_path = yaml_file
        
        chunks.append({
            "source_type": "test_step",
            "source_file": str(rel_path),
            "title": f"{rel_path.stem} - {segment['segment']}",
            "content": content.strip()
        })
    
    return chunks


def main():
    """主函数"""
    test_steps_dir = Path("src/qywx_ai_bot/resource/knowledge/test_steps")
    all_chunks = []
    
    print(f"开始处理 Test Steps...")
    print(f"目录: {test_steps_dir.absolute()}")
    print("-" * 50)
    
    file_count = 0
    for yaml_file in test_steps_dir.rglob("*.yaml"):
        file_count += 1
        print(f"\n[{file_count}] 处理: {yaml_file.relative_to(test_steps_dir)}")
        try:
            chunks = chunk_test_steps_by_segment(yaml_file)
            all_chunks.extend(chunks)
            print(f"  [OK] 生成 {len(chunks)} 个chunks")
        except Exception as e:
            print(f"  [ERROR] 错误: {e}")
    
    # 保存到JSON
    output_file = "test_step_chunks.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(all_chunks, f, ensure_ascii=False, indent=2)
    
    print("\n" + "=" * 50)
    print(f"处理文件: {file_count} 个")
    print(f"总计chunks: {len(all_chunks)} 个")
    print(f"已保存到: {output_file}")


if __name__ == "__main__":
    main()

