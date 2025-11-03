"""索引构建器（向量 + BM25）"""
import json
import pickle
import argparse
from pathlib import Path
from typing import List, Dict, Tuple
from rank_bm25 import BM25Okapi
import chromadb
from chromadb.config import Settings
from transformers import AutoModel, AutoTokenizer
import torch


class Indexer:
    def __init__(self, model_name: str = "BAAI/bge-m3"):
        """初始化索引器，加载嵌入模型"""
        print(f"加载嵌入模型: {model_name}")
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModel.from_pretrained(model_name)
        self.model.eval()
        
        if torch.cuda.is_available():
            self.model = self.model.cuda()
            print("使用 GPU")
        else:
            print("使用 CPU")
    
    def encode_text(self, texts: List[str]) -> List[List[float]]:
        """生成文本嵌入"""
        encoded_input = self.tokenizer(
            texts,
            padding=True,
            truncation=True,
            return_tensors='pt',
            max_length=512
        )
        
        if torch.cuda.is_available():
            encoded_input = {k: v.cuda() for k, v in encoded_input.items()}
        
        with torch.no_grad():
            model_output = self.model(**encoded_input)
            # 使用 [CLS] token 的嵌入
            embeddings = model_output.last_hidden_state[:, 0, :].cpu().numpy()
        
        # 归一化
        import numpy as np
        norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
        embeddings = embeddings / norms
        
        return embeddings.tolist()
    
    def build_bm25_index(self, chunks: List[Dict]) -> Tuple[BM25Okapi, List[Dict]]:
        """构建 BM25 索引，返回索引和对应的 chunks 列表"""
        print("构建 BM25 索引...")
        # 准备语料库（tokenize）
        tokenized_corpus = []
        chunks_list = []  # 保存对应的 chunks
        
        for chunk in chunks:
            # 简单分词（中文和英文混合）
            text = chunk['text']
            # 对于中文，可以按字符分割；对于英文，按空格分割
            tokens = []
            import re
            # 中文字符
            chinese_chars = re.findall(r'[\u4e00-\u9fff]', text)
            tokens.extend(chinese_chars)
            # 英文单词
            english_words = re.findall(r'[a-zA-Z]+', text.lower())
            tokens.extend(english_words)
            # Unicode 字符（如 Devanagari）
            unicode_chars = re.findall(r'[\u0900-\u097F]', text)
            tokens.extend(unicode_chars)
            
            tokenized_corpus.append(tokens)
            chunks_list.append(chunk)
        
        bm25 = BM25Okapi(tokenized_corpus)
        print(f"BM25 索引构建完成，包含 {len(tokenized_corpus)} 个文档")
        return bm25, chunks_list
    
    def build_vector_index(self, chunks: List[Dict], index_dir: Path):
        """构建向量索引（Chroma）"""
        print("构建向量索引...")
        
        # 初始化 Chroma
        chroma_path = index_dir / "chroma_db"
        client = chromadb.PersistentClient(
            path=str(chroma_path),
            settings=Settings(anonymized_telemetry=False)
        )
        
        # 获取或创建集合
        collection = client.get_or_create_collection(
            name="plonkit_chunks",
            metadata={"description": "Plonkit country pages chunks"}
        )
        
        # 批量生成嵌入（避免内存问题）
        batch_size = 32
        all_ids = []
        all_texts = []
        all_embeddings = []
        all_metadatas = []
        
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i:i+batch_size]
            texts = [chunk['text'] for chunk in batch]
            
            print(f"  处理批次 {i//batch_size + 1}/{(len(chunks)-1)//batch_size + 1}")
            embeddings = self.encode_text(texts)
            
            for j, chunk in enumerate(batch):
                all_ids.append(chunk['id'])
                all_texts.append(chunk['text'])
                all_embeddings.append(embeddings[j])
                all_metadatas.append({
                    'url': chunk['url'],
                    'country': chunk['country'],
                    'section_path': json.dumps(chunk['section_path'], ensure_ascii=False),
                    'char_count': chunk['char_count']
                })
        
        # 添加到集合
        collection.add(
            ids=all_ids,
            documents=all_texts,
            embeddings=all_embeddings,
            metadatas=all_metadatas
        )
        
        print(f"向量索引构建完成，包含 {len(all_ids)} 个文档")
    
    def save_chunks_index(self, chunks: List[Dict], index_dir: Path):
        """保存块索引（用于快速查找）"""
        chunks_dict = {chunk['id']: chunk for chunk in chunks}
        chunks_path = index_dir / "chunks.pkl"
        with open(chunks_path, 'wb') as f:
            pickle.dump(chunks_dict, f)
        print(f"块索引保存到: {chunks_path}")


def main():
    parser = argparse.ArgumentParser(description='构建索引')
    parser.add_argument(
        '--input',
        default='data/chunked.jsonl',
        help='输入 JSONL 文件路径'
    )
    parser.add_argument(
        '--output',
        default='index/',
        help='索引输出目录'
    )
    parser.add_argument(
        '--model',
        default='BAAI/bge-m3',
        help='嵌入模型名称'
    )
    
    args = parser.parse_args()
    input_path = Path(args.input)
    index_dir = Path(args.output)
    index_dir.mkdir(parents=True, exist_ok=True)
    
    # 加载数据
    print(f"加载数据: {input_path}")
    chunks = []
    with open(input_path, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip():
                chunks.append(json.loads(line))
    
    print(f"总计 {len(chunks)} 个块")
    
    # 构建索引
    indexer = Indexer(model_name=args.model)
    
    # BM25 索引
    bm25, chunks_list = indexer.build_bm25_index(chunks)
    bm25_path = index_dir / "bm25.pkl"
    with open(bm25_path, 'wb') as f:
        pickle.dump(bm25, f)
    print(f"BM25 索引保存到: {bm25_path}")
    
    # 保存文档列表（用于 BM25 检索）- 确保与 chunks 对应
    doc_list_path = index_dir / "doc_list.pkl"
    with open(doc_list_path, 'wb') as f:
        pickle.dump([chunk['text'] for chunk in chunks_list], f)
    
    # 保存 chunks 映射（用于快速查找）
    chunks_index_path = index_dir / "chunks_bm25_index.pkl"
    with open(chunks_index_path, 'wb') as f:
        pickle.dump(chunks_list, f)
    
    # 向量索引
    indexer.build_vector_index(chunks, index_dir)
    
    # 保存块索引
    indexer.save_chunks_index(chunks, index_dir)
    
    print("索引构建完成！")


if __name__ == '__main__':
    main()
