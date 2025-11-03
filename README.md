# GeoK Discord Bot - Plonkit RAG 问答系统

基于 Plonkit 国家页内容的 Discord 机器人，支持智能问答、图片识别和记忆管理。

## 功能特性

- 🤖 **智能问答**：基于 RAG（检索增强生成）技术，从 Plonkit 数据库中检索并生成答案
- 🖼️ **图片识别**：支持上传 GeoGuessr 街景图片，自动识别线索并讲解
- 📚 **记忆管理**：支持添加和管理自定义记忆点（需要管理员权限）
- 🎲 **随机问答**：支持随机获取 meta 信息，每次结果不同
- 🔍 **混合检索**：结合 BM25 和向量检索，提高答案准确性

## 环境要求

- Python 3.8+
- 至少 2-4GB RAM
- 磁盘空间：约 2GB（用于模型和索引）

## 安装

### 1. 克隆仓库

```bash
git clone https://github.com/TesllaW/dc-bot-ai-tuxunwendang.git
cd dc-bot-ai-tuxunwendang
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 环境变量配置

创建 `.env` 文件或设置环境变量：

```bash
# Discord Bot Token（必需）
export DISCORD_BOT_TOKEN="your-discord-bot-token"

# LLM 配置（必需，二选一）
# 使用 OpenAI
export OPENAI_API_KEY="your-openai-api-key"
export LLM_PROVIDER="openai"
export OPENAI_MODEL="gpt-4o-mini"  # 可选

# 或使用 Anthropic
export ANTHROPIC_API_KEY="your-anthropic-api-key"
export LLM_PROVIDER="anthropic"
export ANTHROPIC_MODEL="claude-3-haiku-20240307"  # 可选
```

**Windows PowerShell**：
```powershell
$env:DISCORD_BOT_TOKEN="your-discord-bot-token"
$env:OPENAI_API_KEY="your-openai-api-key"
$env:LLM_PROVIDER="openai"
```

### 4. 准备数据索引

确保已有 `index/` 目录和数据索引。如果还没有，请先运行：

```bash
# 构建索引（需要先有数据）
python indexer.py --input data/chunked.jsonl --output index/
```

## 使用

### 启动 Discord Bot

```bash
python discord_bot.py
```

### 交互式问答（可选）

```bash
python chat.py
```

### FastAPI 接口（可选）

```bash
python api.py
# 或使用 uvicorn
uvicorn api:app --host 0.0.0.0 --port 8000
```

## Discord Bot 命令

### 基本使用

- **@机器人提问**：直接在频道中 @GeoK 并提问
- **!ask <问题>**：使用命令提问
- **上传图片**：@GeoK 并发送图片，自动识别并讲解

### 管理员命令

- **!addmemory <记忆内容>**：添加新的记忆点（需要管理员确认）
- **!listmemory**：查看所有记忆点
- **!help**：查看帮助信息
- **!ping**：测试 bot 是否在线

### 示例

```
@GeoK 巴西的电线杆有什么特征？
@GeoK 给我随机讲几个meta
!ask 马拉地语有什么特别的符号？
```

## 项目结构

```
.
├── discord_bot.py          # Discord Bot 主程序
├── rag_service.py          # RAG 服务核心
├── api.py                  # FastAPI 接口
├── chat.py                 # 交互式命令行
├── indexer.py              # 索引构建工具
├── scraper.py              # 数据抓取工具
├── chunker.py              # 数据分块工具
├── chunker.py             # 数据处理工具
├── utils.py                # 工具函数
├── extra_memory.txt        # 额外记忆点存储
├── index/                  # 索引目录
├── data/                   # 数据目录
└── requirements.txt        # 依赖列表
```

## 主要技术栈

- **Discord.py**：Discord Bot 框架
- **LangChain**：LLM 集成
- **ChromaDB**：向量数据库
- **BM25**：关键词检索
- **Transformers**：嵌入模型（BAAI/bge-m3）
- **OpenAI/Anthropic**：大语言模型 API

## 数据来源

- **Plonkit**：GeoGuessr 国家页内容
- **语雀**：图寻文档内容

## 注意事项

1. **API Key 安全**：请勿将 API key 提交到版本控制系统
2. **索引构建**：首次使用需要构建索引，可能需要较长时间
3. **模型下载**：首次运行会自动下载嵌入模型（约 1.5GB）
4. **管理员权限**：某些命令需要服务器管理员权限

## 许可证

本项目仅供学习交流使用。

## 贡献

欢迎提交 Issue 和 Pull Request！

## 作者

TesllaW
