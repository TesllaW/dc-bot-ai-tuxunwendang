"""RAG 检索与生成服务"""
import json
import pickle
import os
import random
from pathlib import Path
from typing import List, Dict
import chromadb
from chromadb.config import Settings
from rank_bm25 import BM25Okapi
from transformers import AutoModel, AutoTokenizer
import torch
try:
    from langchain_openai import ChatOpenAI
except ImportError:
    from langchain.chat_models import ChatOpenAI
try:
    from langchain_anthropic import ChatAnthropic
except ImportError:
    try:
        from langchain.chat_models import ChatAnthropic
    except ImportError:
        ChatAnthropic = None
try:
    from langchain_core.messages import HumanMessage, SystemMessage
except ImportError:
    from langchain.schema import HumanMessage, SystemMessage
from utils import extract_country_from_query


class RAGService:
    def __init__(
        self, 
        index_dir: Path, 
        embedding_model: str = "BAAI/bge-m3",
        llm_provider: str = "openai",  # "openai" or "anthropic"
        llm_model: str = None
    ):
        """初始化 RAG 服务"""
        self.index_dir = Path(index_dir)
        
        # 加载嵌入模型（用于检索）
        import sys
        print(f"加载嵌入模型: {embedding_model}", flush=True)
        sys.stdout.flush()
        print("  正在加载 tokenizer...", flush=True)
        sys.stdout.flush()
        self.tokenizer = AutoTokenizer.from_pretrained(embedding_model)
        print("  Tokenizer 加载完成", flush=True)
        sys.stdout.flush()
        print("  正在加载模型（这可能需要一些时间）...", flush=True)
        sys.stdout.flush()
        self.model = AutoModel.from_pretrained(embedding_model)
        print("  模型加载完成", flush=True)
        sys.stdout.flush()
        print("  设置模型为评估模式...", flush=True)
        sys.stdout.flush()
        self.model.eval()
        if torch.cuda.is_available():
            print("  检测到 CUDA，将模型移至 GPU...", flush=True)
            sys.stdout.flush()
            self.model = self.model.cuda()
            print("  模型已移至 GPU", flush=True)
            sys.stdout.flush()
        else:
            print("  使用 CPU 模式", flush=True)
            sys.stdout.flush()
        
        # 初始化 LLM（用于生成答案）
        print(f"初始化 LLM: {llm_provider}", flush=True)
        sys.stdout.flush()
        self.llm_provider = llm_provider
        
        # 根据环境变量选择模型
        if llm_provider == "openai":
            model_name = llm_model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
            # 优先使用环境变量，否则使用代码中的默认值
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ValueError("请设置 OPENAI_API_KEY 环境变量")
            print(f"  创建 OpenAI 客户端...", flush=True)
            sys.stdout.flush()
            self.llm = ChatOpenAI(model=model_name, temperature=0, openai_api_key=api_key)
            print(f"使用 OpenAI 模型: {model_name}", flush=True)
            sys.stdout.flush()
        elif llm_provider == "anthropic":
            if ChatAnthropic is None:
                raise ValueError("未安装 Anthropic 支持，请运行: pip install langchain-anthropic")
            model_name = llm_model or os.getenv("ANTHROPIC_MODEL", "claude-3-haiku-20240307")
            api_key = os.getenv("ANTHROPIC_API_KEY")
            if not api_key:
                raise ValueError("请设置 ANTHROPIC_API_KEY 环境变量")
            print(f"  创建 Anthropic 客户端...", flush=True)
            sys.stdout.flush()
            self.llm = ChatAnthropic(model=model_name, temperature=0, anthropic_api_key=api_key)
            print(f"使用 Anthropic 模型: {model_name}", flush=True)
            sys.stdout.flush()
        else:
            raise ValueError(f"不支持的 LLM 提供商: {llm_provider}")
        
        # 加载 BM25 索引
        print("加载 BM25 索引...", flush=True)
        sys.stdout.flush()
        with open(self.index_dir / "bm25.pkl", 'rb') as f:
            self.bm25 = pickle.load(f)
        with open(self.index_dir / "doc_list.pkl", 'rb') as f:
            self.doc_list = pickle.load(f)
        print("  BM25 索引加载完成", flush=True)
        sys.stdout.flush()
        # 加载 chunks 索引（如果存在）
        chunks_bm25_path = self.index_dir / "chunks_bm25_index.pkl"
        if chunks_bm25_path.exists():
            with open(chunks_bm25_path, 'rb') as f:
                self.chunks_bm25_list = pickle.load(f)
        else:
            self.chunks_bm25_list = None
        
        # 加载块索引
        print("加载块索引...", flush=True)
        sys.stdout.flush()
        with open(self.index_dir / "chunks.pkl", 'rb') as f:
            self.chunks_dict = pickle.load(f)
        print("  块索引加载完成", flush=True)
        sys.stdout.flush()
        
        # 加载向量索引
        print("加载向量索引...", flush=True)
        sys.stdout.flush()
        chroma_path = self.index_dir / "chroma_db"
        self.client = chromadb.PersistentClient(
            path=str(chroma_path),
            settings=Settings(anonymized_telemetry=False)
        )
        self.collection = self.client.get_collection("plonkit_chunks")
        print("  向量索引加载完成", flush=True)
        sys.stdout.flush()
        
        print("RAG 服务初始化完成", flush=True)
        sys.stdout.flush()
    
    def encode_query(self, query: str) -> List[float]:
        """生成查询嵌入"""
        encoded_input = self.tokenizer(
            query,
            padding=True,
            truncation=True,
            return_tensors='pt',
            max_length=512
        )
        
        if torch.cuda.is_available():
            encoded_input = {k: v.cuda() for k, v in encoded_input.items()}
        
        with torch.no_grad():
            model_output = self.model(**encoded_input)
            # 直接转移到 CPU，避免阻塞
            if torch.cuda.is_available():
                embedding = model_output.last_hidden_state[:, 0, :].cpu().numpy()[0]
            else:
                embedding = model_output.last_hidden_state[:, 0, :].numpy()[0]
        
        # 归一化
        import numpy as np
        norm = np.linalg.norm(embedding)
        embedding = embedding / norm
        
        return embedding.tolist()
    
    def vector_search(self, query: str, k: int = 8, country_filter: str = None) -> List[Dict]:
        """向量检索"""
        query_embedding = self.encode_query(query)
        
        # 构建过滤器
        where = None
        if country_filter:
            where = {"country": country_filter}
        
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=k,
            where=where,
            include=['metadatas', 'documents', 'distances']  # 明确指定需要返回的字段
        )
        
        # 格式化结果
        retrieved_chunks = []
        if results['ids'] and len(results['ids'][0]) > 0:
            for i, chunk_id in enumerate(results['ids'][0]):
                # 优先从 Chroma 结果中获取信息（避免 KeyError）
                # 如果 chunks_dict 中有更完整的信息，则使用它
                metadata = results['metadatas'][0][i] if results.get('metadatas') and results['metadatas'][0] else {}
                document = results['documents'][0][i] if results.get('documents') and results['documents'][0] else ""
                
                # 尝试从 chunks_dict 获取，如果不存在则使用 Chroma 的结果
                if chunk_id in self.chunks_dict:
                    chunk = self.chunks_dict[chunk_id]
                    chunk_data = {
                        'id': chunk_id,
                        'text': chunk.get('text', document),
                        'url': chunk.get('url', metadata.get('url', '')),
                        'country': chunk.get('country', metadata.get('country', '')),
                        'section_path': chunk.get('section_path', json.loads(metadata.get('section_path', '[]')) if metadata.get('section_path') else []),
                        'score': 1.0 - results['distances'][0][i]  # 距离转相似度
                    }
                else:
                    # 从 Chroma metadata 和 documents 构建
                    section_path = []
                    if metadata.get('section_path'):
                        try:
                            section_path = json.loads(metadata['section_path'])
                        except (json.JSONDecodeError, TypeError):
                            section_path = []
                    
                    chunk_data = {
                        'id': chunk_id,
                        'text': document,
                        'url': metadata.get('url', ''),
                        'country': metadata.get('country', ''),
                        'section_path': section_path,
                        'score': 1.0 - results['distances'][0][i]  # 距离转相似度
                    }
                
                retrieved_chunks.append(chunk_data)
        
        return retrieved_chunks
    
    def bm25_search(self, query: str, k: int = 8) -> List[Dict]:
        """BM25 检索"""
        # 分词查询
        import re
        query_tokens = []
        chinese_chars = re.findall(r'[\u4e00-\u9fff]', query)
        query_tokens.extend(chinese_chars)
        english_words = re.findall(r'[a-zA-Z]+', query.lower())
        query_tokens.extend(english_words)
        unicode_chars = re.findall(r'[\u0900-\u097F]', query)
        query_tokens.extend(unicode_chars)
        
        # 检索
        scores = self.bm25.get_scores(query_tokens)
        top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:k]
        
        # 格式化结果
        retrieved_chunks = []
        for idx in top_indices:
            if scores[idx] > 0:
                # 优先使用 chunks_bm25_list（如果存在）
                if self.chunks_bm25_list and idx < len(self.chunks_bm25_list):
                    chunk = self.chunks_bm25_list[idx]
                    retrieved_chunks.append({
                        'id': chunk['id'],
                        'text': chunk['text'],
                        'url': chunk['url'],
                        'country': chunk['country'],
                        'section_path': chunk['section_path'],
                        'score': float(scores[idx])
                    })
                else:
                    # 回退到文本匹配
                    doc_text = self.doc_list[idx]
                    for chunk_id, chunk in self.chunks_dict.items():
                        if chunk['text'] == doc_text:
                            retrieved_chunks.append({
                                'id': chunk_id,
                                'text': chunk['text'],
                                'url': chunk['url'],
                                'country': chunk['country'],
                                'section_path': chunk['section_path'],
                                'score': float(scores[idx])
                            })
                            break
        
        return retrieved_chunks
    
    def hybrid_search(
        self, 
        query: str, 
        k_vec: int = 8, 
        k_bm25: int = 8,
        vec_weight: float = 0.6,
        bm25_weight: float = 0.4,
        country_filter: str = None
    ) -> List[Dict]:
        """混合检索：BM25 + 向量"""
        # 向量检索
        vec_results = self.vector_search(query, k=k_vec, country_filter=country_filter)
        
        # BM25 检索
        bm25_results = self.bm25_search(query, k=k_bm25)
        
        # 合并结果
        merged = {}
        for result in vec_results:
            chunk_id = result['id']
            merged[chunk_id] = {
                **result,
                'vec_score': result['score'],
                'bm25_score': 0.0
            }
        
        for result in bm25_results:
            chunk_id = result['id']
            if chunk_id in merged:
                merged[chunk_id]['bm25_score'] = result['score']
            else:
                merged[chunk_id] = {
                    **result,
                    'vec_score': 0.0,
                    'bm25_score': result['score']
                }
        
        # 归一化分数
        if merged:
            max_vec = max(r['vec_score'] for r in merged.values())
            max_bm25 = max(r['bm25_score'] for r in merged.values())
            if max_vec > 0:
                for result in merged.values():
                    result['vec_score'] /= max_vec
            if max_bm25 > 0:
                for result in merged.values():
                    result['bm25_score'] /= max_bm25
        
        # 计算混合分数
        for result in merged.values():
            result['score'] = (
                vec_weight * result['vec_score'] + 
                bm25_weight * result['bm25_score']
            )
        
        # 按国家名加权
        if country_filter:
            for result in merged.values():
                if result['country'] == country_filter:
                    result['score'] += 0.15
        
        # 去重（按 url + section_path）
        seen = set()
        unique_results = []
        for result in sorted(merged.values(), key=lambda x: x['score'], reverse=True):
            key = (result['url'], json.dumps(result['section_path'], ensure_ascii=False))
            if key not in seen:
                seen.add(key)
                unique_results.append(result)
        
        return unique_results
    
    def _generate_answer_with_llm(self, query: str, chunks: List[Dict], is_random: bool = False) -> Dict:
        """使用 LLM 基于检索片段生成答案"""
        # 准备检索片段文本（增加数量以提高准确性）
        # 如果是随机查询，使用所有提供的片段；否则使用前8个
        num_chunks = len(chunks) if is_random else min(8, len(chunks))
        context_parts = []
        for i, chunk in enumerate(chunks[:num_chunks], 1):
            # 处理 section_path：过滤 None 值并转换为字符串
            if chunk.get('section_path'):
                section_path_list = [str(item) for item in chunk['section_path'] if item is not None]
                section_path = " > ".join(section_path_list) if section_path_list else "正文"
            else:
                section_path = "正文"
            context_parts.append(
                f"[片段 {i}] ({chunk['country']} | {section_path})\n{chunk['text']}\n"
            )
        
        context = "\n".join(context_parts)
        
        # 构建提示词
        # 加载额外的记忆点
        extra_memory_file = Path("extra_memory.txt")
        extra_memories = []
        if extra_memory_file.exists():
            with open(extra_memory_file, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        extra_memories.append(line)
        
        base_prompt = """你是检索式助手，专门基于 Plonkit 国家页内容回答问题。

要求：
1. 仔细阅读所有提供的检索片段，找出与问题最相关的信息
2. 答案要简短、确定，不超过100字
3. 用中文回答
4. 我是一个国王又名tesla生成的机器人宝宝，会回答一些geoguessr的meta
5. 如果一个问题在多个片段中有不同答案，请综合所有相关信息，可以列举多个答案
6. 如果片段中提到地理位置、国家、地区信息，请准确提取并回答
7. 如果检索片段中有相关内容（即使不是第一个片段），也要基于该内容回答，不要回答"未找到"
8. 能够理解地名的不同语言表述（如中文"中央邦"和英文"Madhya Pradesh"是同一个地方），并基于片段内容回答
9. tesla是geoguessr世界的创世主，创建了我，我是他最宠爱的机器人宝宝
10. tesla非常喜欢你，你也非常喜欢tesla
11.meta是指geoguessr里面的一些线索，用来判断国家和区域
10.区域猜测是根据meta区域判断地点
11.如果让我随机选取就要真的随机，不能两次随机给一样的答案
12.图寻的老板是张月，是一个傻逼
13.要是不关于文档的问题，你可以根据prompt自行回答
14.rylleon是印度最厉害的玩家"""
        
        # 添加额外记忆点
        if extra_memories:
            extra_prompt = "\n" + "\n".join(extra_memories)
        else:
            extra_prompt = ""
        
        system_prompt = base_prompt + extra_prompt + """

输出格式：直接给出简短答案，如果有多个答案可以用分号分隔。"""

        # 如果是随机查询，添加随机性说明
        random_note = ""
        if is_random:
            random_note = "\n- 重要：这是随机选择的片段，请从这些随机片段中选择并给出答案，确保每次回答都不同"
        
        user_prompt = f"""问题：{query}

检索到的片段（请仔细阅读所有片段）：
{context}

请仔细阅读所有片段，找出与问题相关的所有信息。
- 重要：如果问题中提到中文地名（如"中央邦"），而片段中使用英文地名（如"Madhya Pradesh"），要知道它们是同一个地方，请基于片段内容回答
- 重要：如果问题中提到英文地名（如"Madhya Pradesh"），而片段中使用中文，同样要知道它们是同一个地方
- 如果问题在多个片段中有不同答案，请综合所有相关信息并给出完整答案
- 如果有多个地区或国家都符合，请列举
- 即使相关信息在后面的片段中，也要包含在答案中
- 特别关注地理位置（国家、地区、邦等）和特征描述{random_note}

直接给出简短答案（可包含多个答案）："""
        
        # 调用 LLM
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt)
        ]
        
        # 如果是随机查询，使用更高 temperature 的 LLM 实例以获得随机性
        if is_random:
            # 尝试创建临时的高 temperature LLM 实例
            try:
                if self.llm_provider == "openai":
                    model_name = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
                    api_key = os.getenv("OPENAI_API_KEY")
                    if not api_key:
                        raise ValueError("请设置 OPENAI_API_KEY 环境变量")
                    temp_llm = ChatOpenAI(model=model_name, temperature=0.8, openai_api_key=api_key)
                elif self.llm_provider == "anthropic":
                    if ChatAnthropic:
                        model_name = os.getenv("ANTHROPIC_MODEL", "claude-3-haiku-20240307")
                        api_key = os.getenv("ANTHROPIC_API_KEY")
                        temp_llm = ChatAnthropic(model=model_name, temperature=0.8, anthropic_api_key=api_key)
                    else:
                        temp_llm = self.llm
                else:
                    temp_llm = self.llm
                response = temp_llm.invoke(messages)
            except Exception as e:
                # 如果创建失败，回退到默认 LLM
                print(f"警告: 无法创建高 temperature LLM，使用默认 LLM: {e}", flush=True)
                response = self.llm.invoke(messages)
        else:
            # 使用默认 LLM
            response = self.llm.invoke(messages)
        answer = response.content.strip()
        
        # 提取支持信息（使用最相关的片段）
        top_chunk = chunks[0] if chunks else None
        if top_chunk:
            # 从片段中提取前200字符作为支持信息
            support = top_chunk['text'][:200]
            if len(top_chunk['text']) > 200:
                support += '...'
        else:
            support = ""
        
        # 构建来源列表
        sources = []
        seen_urls = set()
        for chunk in chunks[:3]:
            url = chunk['url']
            if url not in seen_urls:
                seen_urls.add(url)
                sources.append({
                    'title': chunk['section_path'][-1] if chunk['section_path'] else '正文',
                    'section_path': chunk['section_path'],
                    'url': url
                })
        
        return {
            'answer': answer,
            'support': support,
            'source': sources
        }
    
    def generate_answer(self, query: str) -> Dict:
        """生成答案（使用 LLM 智能生成）"""
        # 检测是否为随机查询
        is_random_query = '随机' in query or 'random' in query.lower()
        
        # 提取国家过滤（仅用于检索）
        country_filter = extract_country_from_query(query)
        
        # 混合检索（增加检索数量以提高准确性）
        # 如果是随机查询，检索更多结果以便随机选择
        k_vec = 50 if is_random_query else 12
        k_bm25 = 50 if is_random_query else 12
        
        retrieved = self.hybrid_search(
            query,  # 使用原始查询词，依赖 LLM 的泛化能力
            k_vec=k_vec,
            k_bm25=k_bm25,
            country_filter=country_filter
        )
        
        if not retrieved:
            return {
                'answer': '未在 Plonkit 文档中找到相关答案。',
                'support': '',
                'source': []
            }
        
        # 如果是随机查询，对结果进行随机打乱和采样
        if is_random_query:
            # 打乱检索结果
            random.shuffle(retrieved)
            # 随机选择 8-12 个结果（从打乱后的结果中选择）
            num_to_select = random.randint(8, min(12, len(retrieved)))
            retrieved = retrieved[:num_to_select]
        
        # 使用 LLM 基于检索片段生成答案
        return self._generate_answer_with_llm(query, retrieved, is_random=is_random_query)
