"""一键运行完整流程"""
import subprocess
import sys
from pathlib import Path


def run_command(cmd: list, description: str):
    """运行命令"""
    print(f"\n{'='*60}")
    print(f"步骤: {description}")
    print(f"命令: {' '.join(cmd)}")
    print('='*60)
    
    result = subprocess.run(cmd, capture_output=False)
    if result.returncode != 0:
        print(f"错误: {description} 失败")
        sys.exit(1)
    print(f"完成: {description}\n")


def main():
    """运行完整流程"""
    print("Plonkit RAG 系统 - 完整流程")
    print("="*60)
    
    # 步骤1: 抓取数据
    countries = ['india', 'nepal', 'cambodia', 'sri-lanka', 'bangladesh']
    run_command(
        ['python', 'scraper.py', '--countries'] + countries,
        "抓取 Plonkit 国家页"
    )
    
    # 步骤2: 清洗与分块
    run_command(
        ['python', 'chunker.py', '--input-dir', 'data/raw', '--output', 'data/chunked.jsonl'],
        "清洗与分块数据"
    )
    
    # 步骤3: 构建索引
    run_command(
        ['python', 'indexer.py', '--input', 'data/chunked.jsonl', '--output', 'index/'],
        "构建索引（向量 + BM25）"
    )
    
    # 步骤4: 运行测试
    run_command(
        ['python', 'test_qa.py'],
        "运行测试用例"
    )
    
    print("\n" + "="*60)
    print("流程完成！")
    print("\n启动 API 服务:")
    print("  python api.py")
    print("\n或使用:")
    print("  uvicorn api:app --host 0.0.0.0 --port 8000")


if __name__ == '__main__':
    main()
