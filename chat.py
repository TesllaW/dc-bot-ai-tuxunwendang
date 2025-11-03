"""交互式对话脚本"""
import sys
import io
from pathlib import Path
from rag_service import RAGService

# 设置输出编码为 UTF-8（Windows 兼容）
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def main():
    """交互式问答"""
    index_dir = Path("index")
    if not index_dir.exists():
        print("错误: 索引目录不存在，请先运行 indexer.py")
        return
    
    # 从环境变量获取 LLM 配置
    import os
    llm_provider = os.getenv("LLM_PROVIDER", "openai")
    llm_model = os.getenv("LLM_MODEL")
    
    print("正在初始化 RAG 服务...")
    print(f"LLM 提供商: {llm_provider}")
    try:
        rag_service = RAGService(index_dir, llm_provider=llm_provider, llm_model=llm_model)
        print("RAG 服务初始化完成！\n")
    except Exception as e:
        print(f"初始化失败: {e}")
        return
    
    print("=" * 60)
    print("Plonkit RAG 问答系统")
    print("=" * 60)
    print("输入问题开始对话（输入 'quit' 或 'exit' 退出）\n")
    
    while True:
        try:
            # 获取用户输入
            query = input("问题: ").strip()
            
            if not query:
                continue
            
            if query.lower() in ['quit', 'exit', '退出', 'q']:
                print("\n再见！")
                break
            
            # 生成答案
            print("\n正在思考...")
            result = rag_service.generate_answer(query)
            
            # 显示结果（只显示答案）
            print(f"\n答案: {result['answer']}\n")
            
        except KeyboardInterrupt:
            print("\n\n再见！")
            break
        except Exception as e:
            print(f"\n错误: {e}\n")

if __name__ == "__main__":
    main()
