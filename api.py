"""FastAPI 接口"""
from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from pathlib import Path
import time

# 延迟导入以避免启动时错误
try:
    from rag_service import RAGService
except ImportError as e:
    print(f"警告: 无法导入 RAGService: {e}")
    RAGService = None

app = FastAPI(title="Plonkit RAG API", version="1.0.0")

# 全局服务实例
rag_service = None


@app.on_event("startup")
async def startup():
    """启动时加载 RAG 服务"""
    global rag_service
    index_dir = Path("index")
    if not index_dir.exists():
        raise Exception(f"索引目录不存在: {index_dir}")
    
    # 从环境变量获取 LLM 配置
    import os
    llm_provider = os.getenv("LLM_PROVIDER", "openai")  # "openai" 或 "anthropic"
    llm_model = os.getenv("LLM_MODEL")  # 可选，使用默认值
    
    print("正在初始化 RAG 服务...")
    print(f"LLM 提供商: {llm_provider}")
    rag_service = RAGService(
        index_dir=index_dir,
        llm_provider=llm_provider,
        llm_model=llm_model
    )
    print("RAG 服务初始化完成")


@app.get("/healthz")
async def healthz():
    """健康检查"""
    return {"status": "ok"}


@app.get("/ask")
async def ask(q: str = Query(..., description="问题")):
    """问答接口"""
    if not rag_service:
        return JSONResponse(
            status_code=503,
            content={"error": "服务未就绪"}
        )
    
    start_time = time.time()
    
    try:
        result = rag_service.generate_answer(q)
        
        # 记录指标（简化版）
        elapsed = time.time() - start_time
        
        # 添加元数据（可选）
        result['meta'] = {
            'query': q,
            'elapsed_ms': round(elapsed * 1000, 2)
        }
        
        return result
    
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": str(e)}
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
