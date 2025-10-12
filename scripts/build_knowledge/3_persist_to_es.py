"""向量化并导入Elasticsearch

将切分好的chunks向量化并导入ES
"""
import json
from sentence_transformers import SentenceTransformer
from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk
import sys
import os


def create_index_if_not_exists(es, index_name):
    """创建索引（如果不存在）"""
    if es.indices.exists(index=index_name):
        print(f"索引 {index_name} 已存在")
        return
    
    mapping = {
        "mappings": {
            "properties": {
                "source_type": {"type": "keyword"},
                "source_file": {"type": "keyword"},
                "title": {"type": "text"},
                "content": {"type": "text"},
                "embedding": {
                    "type": "dense_vector",
                    "dims": 768,
                    "index": True,
                    "similarity": "cosine"
                }
            }
        }
    }
    es.indices.create(index=index_name, body=mapping)
    print(f"[OK] 索引 {index_name} 创建成功")


def main():
    """主函数"""
    print("=" * 60)
    print("知识库向量化并导入Elasticsearch")
    print("=" * 60)
    
    # 1. 加载chunks
    print("\n[1/6] 加载chunks...")
    try:
        with open("wiki_chunks.json", encoding='utf-8') as f:
            wiki_chunks = json.load(f)
        print(f"  [OK] Wiki chunks: {len(wiki_chunks)} 个")
    except FileNotFoundError:
        wiki_chunks = []
        print(f"  [SKIP] Wiki chunks文件不存在，跳过")
    
    try:
        with open("test_step_chunks.json", encoding='utf-8') as f:
            test_step_chunks = json.load(f)
        print(f"  [OK] Test Step chunks: {len(test_step_chunks)} 个")
    except FileNotFoundError:
        test_step_chunks = []
        print(f"  [SKIP] Test Step chunks文件不存在，跳过")
    
    all_chunks = wiki_chunks + test_step_chunks
    
    if not all_chunks:
        print("\n[ERROR] 没有找到任何chunks，请先运行1_chunk_wiki.py和2_chunk_test_steps.py")
        sys.exit(1)
    
    print(f"  总计: {len(all_chunks)} 个chunks")
    
    # 2. 加载embedding模型
    print("\n[2/6] 加载Embedding模型...")
    print("  模型: shibing624/text2vec-base-chinese")
    print("  (首次运行会自动下载模型，请耐心等待...)")
    
    model = SentenceTransformer('shibing624/text2vec-base-chinese')
    print("  [OK] 模型加载成功")
    
    # 3. 批量生成embedding
    print("\n[3/6] 生成embeddings...")
    contents = [chunk['content'] for chunk in all_chunks]
    embeddings = model.encode(contents, show_progress_bar=True, batch_size=32)
    
    # 添加embedding到chunks
    for chunk, embedding in zip(all_chunks, embeddings):
        chunk['embedding'] = embedding.tolist()
    
    print(f"  [OK] 生成完成: {len(embeddings)} 个向量")
    
    # 4. 连接ES
    print("\n[4/6] 连接Elasticsearch...")
    
    # 从环境变量读取ES配置
    es_hosts = os.environ.get("ELASTICSEARCH_HOSTS", "localhost:9200")
    es_username = os.environ.get("ELASTICSEARCH_USERNAME", "elastic")
    es_password = os.environ.get("ELASTICSEARCH_PASSWORD", "")
    
    print(f"  地址: {es_hosts}")
    print(f"  用户: {es_username}")
    
    try:
        if es_username and es_password:
            es = Elasticsearch(
                [f"http://{es_hosts}"],
                basic_auth=(es_username, es_password)
            )
        else:
            es = Elasticsearch([f"http://{es_hosts}"])
        
        # 测试连接
        info = es.info()
        print(f"  [OK] 连接成功")
        print(f"    集群: {info['cluster_name']}")
        print(f"    版本: {info['version']['number']}")
    except Exception as e:
        print(f"  [ERROR] 连接失败: {e}")
        sys.exit(1)
    
    # 5. 创建索引
    print("\n[5/6] 创建索引...")
    index_name = "knowledge_base"
    create_index_if_not_exists(es, index_name)
    
    # 6. 批量导入
    print("\n[6/6] 导入到Elasticsearch...")
    actions = [
        {
            "_index": index_name,
            "_id": f"{chunk['source_type']}_{i}",
            "_source": chunk
        }
        for i, chunk in enumerate(all_chunks)
    ]
    
    try:
        success, failed = bulk(es, actions, raise_on_error=False)
        print(f"  [OK] 成功导入: {success} 个")
        if failed:
            print(f"  [ERROR] 失败: {len(failed)} 个")
    except Exception as e:
        print(f"  [ERROR] 导入失败: {e}")
        sys.exit(1)
    
    # 7. 刷新索引
    es.indices.refresh(index=index_name)
    
    print("\n" + "=" * 60)
    print("[SUCCESS] 完成！知识库已成功导入")
    print("=" * 60)


if __name__ == "__main__":
    # 加载环境变量
    from dotenv import load_dotenv
    load_dotenv()
    
    main()

