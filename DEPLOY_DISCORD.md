# Discord Bot 部署指南

## 1. 准备工作

### 1.1 创建 Discord Bot

1. 访问 [Discord Developer Portal](https://discord.com/developers/applications)
2. 点击 "New Application"，创建新应用
3. 进入 "Bot" 页面，点击 "Add Bot"
4. 复制 **Bot Token**（后续需要）
5. 在 "OAuth2" > "URL Generator" 中：
   - 勾选 `bot` 和 `message.content` 权限
   - 复制生成的邀请链接
6. 使用邀请链接将 bot 添加到你的服务器

### 1.2 环境变量

设置以下环境变量：

```bash
# Discord Bot Token（必需）
export DISCORD_BOT_TOKEN="your-bot-token"

# OpenAI API Key（已在代码中设置，也可通过环境变量覆盖）
export OPENAI_API_KEY="your-api-key"  # 可选
export LLM_PROVIDER="openai"  # 可选，默认 openai
```

**Windows PowerShell：**
```powershell
$env:DISCORD_BOT_TOKEN="your-bot-token"
```

## 2. 部署步骤

### 2.1 安装依赖

```bash
pip install -r requirements.txt
```

### 2.2 确保数据已准备好

```bash
# 如果还没构建索引
python scraper.py --countries-file countries.txt
python chunker.py --input-dir data/raw --output data/chunked.jsonl
python indexer.py --input data/chunked.jsonl --output index/
```

### 2.3 启动 Bot

```bash
python discord_bot.py
```

## 3. 使用方法

### 方式一：直接提问

在 Discord 文字频道中直接发送问题：

```
用户: 马拉地语有什么特别的符号？
Bot: **ळ**（Marathi 特有；Hindi 不用）

用户: 印度常见相机代是什么？
Bot: shitcam（低质量相机，常见棕褐色调与车顶圆形模糊）。
```

### 方式二：使用命令

```
!ask 你的问题
!help  # 查看帮助
!ping  # 测试连接
```

## 4. 后台运行（Linux/服务器）

使用 `screen` 或 `tmux`：

```bash
# 使用 screen
screen -S plonkit_bot
python discord_bot.py
# 按 Ctrl+A 然后 D 退出（保持运行）

# 重新连接
screen -r plonkit_bot
```

或使用 `systemd` 服务（推荐生产环境）：

创建 `/etc/systemd/system/plonkit-bot.service`：

```ini
[Unit]
Description=Plonkit Discord Bot
After=network.target

[Service]
Type=simple
User=your-user
WorkingDirectory=/path/to/pilm
Environment="DISCORD_BOT_TOKEN=your-token"
Environment="OPENAI_API_KEY=your-key"
ExecStart=/usr/bin/python3 /path/to/pilm/discord_bot.py
Restart=always

[Install]
WantedBy=multi-user.target
```

启动服务：
```bash
sudo systemctl enable plonkit-bot
sudo systemctl start plonkit-bot
sudo systemctl status plonkit-bot
```

## 5. 故障排查

- **Bot 无法连接**：检查 DISCORD_BOT_TOKEN 是否正确
- **无法回答问题**：检查索引是否已构建（`index/` 目录是否存在）
- **答案错误**：检查 LLM API Key 是否有效

## 6. 性能优化

- 首次加载需要下载模型（BAAI/bge-m3），约 1.5GB
- 每个问题处理时间：约 2-5 秒（取决于 LLM API 响应速度）
- 建议在服务器上运行，保持 24/7 在线
