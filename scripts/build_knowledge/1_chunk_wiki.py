"""Wiki 文档切分脚本

按 ## 标题切分 Wiki 文档
"""
import os
from pathlib import Path
import json


def chunk_wiki_by_h2(md_file):
    """按 ## 标题切分Wiki"""
    chunks = []
    with open(md_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    current_title = None
    current_content = []
    h1_title = None  # 保存一级标题作为前缀
    
    for line in lines:
        # 一级标题
        if line.startswith('# ') and not line.startswith('## '):
            h1_title = line.strip('# ').strip()
        # 二级标题
        elif line.startswith('## '):
            # 保存上一个chunk
            if current_title and current_content:
                full_title = f"{h1_title} > {current_title}" if h1_title else current_title
                chunks.append({
                    "source_type": "wiki",
                    "source_file": str(md_file),
                    "title": full_title,
                    "content": ''.join(current_content).strip()
                })
            
            # 开始新chunk
            current_title = line.strip('# ').strip()
            current_content = []
        else:
            if current_title:  # 只收集二级标题下的内容
                current_content.append(line)
    
    # 保存最后一个chunk
    if current_title and current_content:
        full_title = f"{h1_title} > {current_title}" if h1_title else current_title
        chunks.append({
            "source_type": "wiki",
            "source_file": str(md_file),
            "title": full_title,
            "content": ''.join(current_content).strip()
        })
    
    return chunks


def main():
    """主函数"""
    wiki_dir = Path("src/qywx_ai_bot/resource/knowledge/wiki")
    all_chunks = []
    
    print(f"开始处理 Wiki 文档...")
    print(f"目录: {wiki_dir.absolute()}")
    print("-" * 50)
    
    for md_file in wiki_dir.glob("*.md"):
        print(f"\n处理: {md_file.name}")
        try:
            chunks = chunk_wiki_by_h2(md_file)
            all_chunks.extend(chunks)
            print(f"  [OK] 生成 {len(chunks)} 个chunks")
        except Exception as e:
            print(f"  [ERROR] 错误: {e}")
    
    # 保存到JSON
    output_file = "wiki_chunks.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(all_chunks, f, ensure_ascii=False, indent=2)
    
    print("\n" + "=" * 50)
    print(f"总计: {len(all_chunks)} 个chunks")
    print(f"已保存到: {output_file}")


if __name__ == "__main__":
    main()

