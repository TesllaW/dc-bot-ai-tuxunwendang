"""Discord Bot 集成"""
import os
import sys
import io
from pathlib import Path
import asyncio
from concurrent.futures import ThreadPoolExecutor

# 设置输出编码
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

try:
    import discord
    from discord.ext import commands
except ImportError:
    print("错误: 需要安装 discord.py")
    print("运行: pip install discord.py")
    sys.exit(1)

from rag_service import RAGService
import aiohttp
import base64

# 配置
# 优先使用环境变量，否则使用代码中的默认值
DISCORD_TOKEN = os.getenv("DISCORD_BOT_TOKEN")
if not DISCORD_TOKEN:
    print("错误: 请设置 DISCORD_BOT_TOKEN 环境变量")
    sys.exit(1)
INDEX_DIR = Path("index")
MEMORY_FILE = Path("extra_memory.txt")  # 存储额外记忆点的文件

# 初始化 bot
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='!', intents=intents, help_command=None)  # 禁用默认 help 命令

# RAG 服务实例
rag_service = None

# 线程池执行器（用于执行阻塞操作）
executor = ThreadPoolExecutor(max_workers=2)

# 防止重复处理消息的锁（使用锁 + 集合）
import threading
processing_lock = threading.Lock()
processing_messages = set()
answer_sent_messages = set()  # 已发送答案的消息 ID

# 图片识别函数
async def analyze_image_with_vision(image_url: str) -> str:
    """使用 GPT-4V 或 Claude Vision 识别图片内容"""
    import os
    
    llm_provider = os.getenv("LLM_PROVIDER", "openai")
    
    # 下载图片
    async with aiohttp.ClientSession() as session:
        async with session.get(image_url) as response:
            if response.status != 200:
                raise Exception(f"无法下载图片: HTTP {response.status}")
            image_data = await response.read()
            image_base64 = base64.b64encode(image_data).decode('utf-8')
            content_type = response.headers.get('Content-Type', 'image/jpeg')
    
    # 根据提供商选择不同的 API
    if llm_provider == "openai":
        return await analyze_image_openai(image_base64, content_type)
    elif llm_provider == "anthropic":
        return await analyze_image_anthropic(image_base64, content_type)
    else:
        raise ValueError(f"不支持的视觉识别提供商: {llm_provider}")


async def analyze_image_openai(image_base64: str, content_type: str) -> str:
    """使用 OpenAI GPT-4V 识别图片"""
    try:
        from openai import OpenAI
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("请设置 OPENAI_API_KEY 环境变量")
        
        client = OpenAI(api_key=api_key)
        
        response = client.chat.completions.create(
            model="gpt-4o",  # GPT-4V 模型
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": """这是一张 GeoGuessr 街景图片。请仔细观察图片中的线索，包括：
1. 车牌（如果有）
2. 路标和标志牌
3. 电线杆和基础设施
4. 建筑风格
5. 植被和地形
6. 任何可以识别国家或地区的线索

请详细描述你看到的线索，特别是可以用来判断地理位置的特征。如果看到了特定国家或地区的特征，请明确指出（例如：看到巴西的电线杆、看到俄罗斯的车牌等）。

格式：用中文描述，重点突出地理位置相关的线索。"""
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{content_type};base64,{image_base64}"
                            }
                        }
                    ]
                }
            ],
            max_tokens=500
        )
        
        return response.choices[0].message.content
    except Exception as e:
        raise Exception(f"OpenAI 图片识别失败: {e}")


async def analyze_image_anthropic(image_base64: str, content_type: str) -> str:
    """使用 Anthropic Claude Vision 识别图片"""
    try:
        import anthropic
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("请设置 ANTHROPIC_API_KEY 环境变量")
        
        client = anthropic.Anthropic(api_key=api_key)
        
        message = client.messages.create(
            model="claude-3-5-sonnet-20241022",  # 支持视觉的 Claude 模型
            max_tokens=500,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": content_type,
                                "data": image_base64
                            }
                        },
                        {
                            "type": "text",
                            "text": """这是一张 GeoGuessr 街景图片。请仔细观察图片中的线索，包括：
1. 车牌（如果有）
2. 路标和标志牌
3. 电线杆和基础设施
4. 建筑风格
5. 植被和地形
6. 任何可以识别国家或地区的线索

请详细描述你看到的线索，特别是可以用来判断地理位置的特征。如果看到了特定国家或地区的特征，请明确指出（例如：看到巴西的电线杆、看到俄罗斯的车牌等）。

格式：用中文描述，重点突出地理位置相关的线索。"""
                        }
                    ]
                }
            ]
        )
        
        return message.content[0].text
    except Exception as e:
        raise Exception(f"Anthropic 图片识别失败: {e}")


async def handle_image_analysis(message, rag_service, processing_lock, msg_id, msg_unique_id, processing_messages, answer_sent_messages):
    """处理图片识别和讲解"""
    thinking_msg = None
    try:
        # 获取第一个图片附件
        image_attachment = None
        for att in message.attachments:
            if att.content_type and att.content_type.startswith('image/'):
                image_attachment = att
                break
        
        if not image_attachment:
            with processing_lock:
                processing_messages.discard(msg_id)
                processing_messages.discard(msg_unique_id)
            await message.channel.send("⚠️ 未找到有效的图片附件")
            return
        
        # 发送处理中消息
        thinking_msg = await message.channel.send("🖼️ 正在分析图片...")
        
        # 分析图片
        print(f"开始分析图片: {image_attachment.url}", flush=True)
        sys.stdout.flush()
        
        loop = asyncio.get_event_loop()
        image_description = await analyze_image_with_vision(image_attachment.url)
        
        print(f"图片识别结果: {image_description}", flush=True)
        sys.stdout.flush()
        
        # 将图片描述转换为查询
        # 如果有用户提供的文字，结合起来；否则直接用图片描述
        user_text = message.content.strip()
        # 移除 mention
        user_text = user_text.replace(f'<@{bot.user.id}>', '').replace(f'<@!{bot.user.id}>', '')
        for role in message.role_mentions:
            user_text = user_text.replace(f'<@&{role.id}>', '')
        user_text = user_text.strip()
        
        # 构建查询：图片描述 + 用户文字（如果有）
        if user_text:
            query = f"{image_description}\n\n用户问题：{user_text}\n\n请根据图片中的线索和数据库内容，详细讲解这个地理位置的特征。"
        else:
            query = f"{image_description}\n\n请根据图片中的线索和数据库内容，详细讲解这个地理位置的特征和meta。"
        
        print(f"生成的查询: {query[:200]}...", flush=True)
        sys.stdout.flush()
        
        # 使用 RAG 服务生成答案
        await thinking_msg.edit(content="🔍 正在检索数据库...")
        
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            executor,
            lambda: rag_service.generate_answer(query)
        )
        
        answer = result['answer']
        print(f"生成答案: {answer}", flush=True)
        sys.stdout.flush()
        
        # 标记为已发送
        with processing_lock:
            if msg_id in answer_sent_messages or msg_unique_id in answer_sent_messages:
                print(f"  - [去重-发送前] 答案已发送过，跳过重复发送", flush=True)
                sys.stdout.flush()
                await thinking_msg.delete()
                return
            
            answer_sent_messages.add(msg_id)
            answer_sent_messages.add(msg_unique_id)
            processing_messages.discard(msg_id)
            processing_messages.discard(msg_unique_id)
        
        # 发送答案
        await thinking_msg.edit(content=answer)
        print(f"  - [成功] 图片分析答案已发送", flush=True)
        sys.stdout.flush()
        
    except Exception as e:
        import traceback
        print(f"处理图片时出错: {e}", flush=True)
        traceback.print_exc()
        sys.stdout.flush()
        
        with processing_lock:
            if msg_id not in answer_sent_messages and msg_unique_id not in answer_sent_messages:
                answer_sent_messages.add(msg_id)
                answer_sent_messages.add(msg_unique_id)
                processing_messages.discard(msg_id)
                processing_messages.discard(msg_unique_id)
                try:
                    await thinking_msg.edit(content=f"❌ 错误: {str(e)}")
                except:
                    await message.channel.send(f"❌ 错误: {str(e)}")
    finally:
        # 确保清理
        with processing_lock:
            processing_messages.discard(msg_id)
            processing_messages.discard(msg_unique_id)


# 定期清理过期的消息 ID（避免内存泄漏）
async def cleanup_old_messages():
    """定期清理过期的消息 ID"""
    import asyncio
    while True:
        await asyncio.sleep(300)  # 每5分钟清理一次
        with processing_lock:
            # 清理超过5分钟的消息（假设不会有超过5分钟的处理）
            # 这里我们只清理 answer_sent_messages，保留最近的1000条
            if len(answer_sent_messages) > 1000:
                # 简单清理：保留一半
                answer_sent_messages.clear()  # 或者使用更复杂的LRU策略
            print(f"清理完成，当前跟踪的消息数: {len(answer_sent_messages)}", flush=True)


@bot.event
async def on_ready():
    """Bot 启动时加载 RAG 服务"""
    global rag_service
    import sys
    sys.stdout.flush()
    print(f'Bot 已登录为 {bot.user}', flush=True)
    print(f'Bot ID: {bot.user.id}', flush=True)
    sys.stdout.flush()
    
    # 加载 RAG 服务
    if not INDEX_DIR.exists():
        print(f"错误: 索引目录不存在: {INDEX_DIR}", flush=True)
        print("请先运行 indexer.py 构建索引", flush=True)
        sys.stdout.flush()
        await bot.close()
        return
    
    try:
        import os
        llm_provider = os.getenv("LLM_PROVIDER", "openai")
        llm_model = os.getenv("LLM_MODEL")
        
        print("正在初始化 RAG 服务...", flush=True)
        print(f"  - LLM Provider: {llm_provider}", flush=True)
        print(f"  - LLM Model: {llm_model or '默认'}", flush=True)
        sys.stdout.flush()
        
        rag_service = RAGService(
            index_dir=INDEX_DIR,
            llm_provider=llm_provider,
            llm_model=llm_model
        )
        print("RAG 服务初始化完成！", flush=True)
        print("Bot 已就绪，可以接收消息！", flush=True)
        sys.stdout.flush()
        
        # 设置 bot 状态
        await bot.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.listening,
                name="Plonkit 问答 | @GeoK 提问"
            )
        )
        
        # 启动清理任务
        asyncio.create_task(cleanup_old_messages())
    except Exception as e:
        import traceback
        print(f"初始化失败: {e}", flush=True)
        traceback.print_exc()
        sys.stdout.flush()
        await bot.close()


@bot.event
async def on_message(message):
    """处理消息"""
    # 忽略 bot 自己的消息
    if message.author == bot.user:
        return
    
    # 防止重复处理同一消息（使用线程锁确保原子性）
    # 使用更严格的 ID：频道ID + 消息ID + 时间戳（精确到秒）
    msg_unique_id = f"{message.channel.id}-{message.id}-{message.created_at.timestamp():.0f}"
    msg_id = f"{message.channel.id}-{message.id}"  # 保持兼容性
    
    # 使用锁确保线程安全 - 在函数最开始就检查，尽早返回
    with processing_lock:
        # 检查是否已处理或正在处理（同时检查两个ID格式）
        if (msg_id in processing_messages or msg_id in answer_sent_messages or 
            msg_unique_id in processing_messages or msg_unique_id in answer_sent_messages):
            print(f"  - [去重] 消息已处理过，忽略: {msg_id} (唯一ID: {msg_unique_id}) | 处理中: {msg_id in processing_messages}, 已发送: {msg_id in answer_sent_messages}", flush=True)
            sys.stdout.flush()
            return
        # 标记为正在处理（立即标记，防止并发）- 同时使用两种ID格式
        processing_messages.add(msg_id)
        processing_messages.add(msg_unique_id)
        print(f"  - [锁定] 标记消息为处理中: {msg_id} (唯一ID: {msg_unique_id})", flush=True)
        sys.stdout.flush()
    
    # 这里之后，消息已经在 processing_messages 中，如果再次调用会直接返回
    
    # 调试：打印所有消息
    print(f"[消息] 来自 {message.author}: {message.content}", flush=True)
    print(f"  - 频道类型: {type(message.channel).__name__}", flush=True)
    print(f"  - 用户 mention: {bot.user.mentioned_in(message)}", flush=True)
    print(f"  - 用户 mentions: {message.mentions}", flush=True)
    print(f"  - 角色 mentions: {message.role_mentions}", flush=True)
    print(f"  - Bot ID: {bot.user.id}", flush=True)
    if message.guild:
        bot_member = message.guild.get_member(bot.user.id)
        if bot_member:
            print(f"  - Bot 角色: {[r.name for r in bot_member.roles]}", flush=True)
    sys.stdout.flush()
    
    # 处理命令（由 commands 处理）
    if message.content.startswith(bot.command_prefix):
        await bot.process_commands(message)
        # 命令处理完后也要清理标记（两种ID格式都清理）
        with processing_lock:
            processing_messages.discard(msg_id)
            processing_messages.discard(msg_unique_id)
        return
    
    # 如果在文字频道中，且提到了 bot，才处理问题
    if isinstance(message.channel, discord.TextChannel):
        # 检查是否提到 bot（多种方式）
        # 1. 使用 Discord API 的 mentioned_in 方法（用户 mention）
        # 2. 检查消息中是否包含 bot 的用户 ID
        # 3. 检查是否提到了 bot 的角色（role mention）
        is_user_mentioned = (
            bot.user.mentioned_in(message) or
            f'<@{bot.user.id}>' in message.content or
            f'<@!{bot.user.id}>' in message.content
        )
        
        # 检查角色 mention：如果消息中有角色 mention，且 bot 是该服务器的成员，检查是否提到了 bot 的角色
        is_role_mentioned = False
        if message.guild and message.role_mentions:
            # 获取 bot 在该服务器中的所有角色
            bot_member = message.guild.get_member(bot.user.id)
            if bot_member:
                bot_roles = set(role.id for role in bot_member.roles)
                mentioned_roles = set(role.id for role in message.role_mentions)
                # 如果有交集，说明提到了 bot 的角色
                is_role_mentioned = bool(bot_roles & mentioned_roles)
        
        is_mentioned = is_user_mentioned or is_role_mentioned
        
        print(f"  - 用户 mention: {is_user_mentioned}, 角色 mention: {is_role_mentioned}", flush=True)
        sys.stdout.flush()
        
        if not is_mentioned:
            print("  - 未提到 bot，忽略消息", flush=True)
            sys.stdout.flush()
            # 未提到 bot，清理标记（两种ID格式都清理）
            with processing_lock:
                processing_messages.discard(msg_id)
                processing_messages.discard(msg_unique_id)
            return
        
        print("  - Bot 被提到，开始处理", flush=True)
        sys.stdout.flush()
        
        # 检查 RAG 服务是否就绪
        if not rag_service:
            print(f"收到消息但 RAG 服务未就绪: {message.content}", flush=True)
            sys.stdout.flush()
            await message.channel.send("⚠️ RAG 服务正在初始化中，请稍候...")
            return
        
        content = message.content.strip()
        
        # 检查是否有图片附件
        has_image = message.attachments and any(
            att.content_type and att.content_type.startswith('image/') 
            for att in message.attachments
        )
        
        print(f"收到消息: {content} (来自: {message.author})", flush=True)
        print(f"  - 是否有图片附件: {has_image}", flush=True)
        if has_image:
            for att in message.attachments:
                if att.content_type and att.content_type.startswith('image/'):
                    print(f"  - 图片附件: {att.filename}, URL: {att.url}", flush=True)
        sys.stdout.flush()
        
        # 如果有图片附件，优先处理图片识别
        if has_image:
            # 处理图片识别模式
            await handle_image_analysis(message, rag_service, processing_lock, msg_id, msg_unique_id, processing_messages, answer_sent_messages)
            return
        
        # 移除 @bot 标记（包括用户 mention 和角色 mention）
        query = content
        # 移除用户 mention
        query = query.replace(f'<@{bot.user.id}>', '').replace(f'<@!{bot.user.id}>', '')
        # 移除角色 mention（如果有）
        for role in message.role_mentions:
            query = query.replace(f'<@&{role.id}>', '')
        query = query.strip()
        print(f"处理后的问题: '{query}'", flush=True)
        sys.stdout.flush()
        
        if not query:
            print("消息内容为空，发送默认回复", flush=True)
            sys.stdout.flush()
            # 检查是否已发送过（两种ID格式都检查）
            with processing_lock:
                if msg_id in answer_sent_messages or msg_unique_id in answer_sent_messages:
                    print(f"  - [去重] 默认回复已发送过 (消息ID: {msg_id}, 唯一ID: {msg_unique_id})", flush=True)
                    sys.stdout.flush()
                    processing_messages.discard(msg_id)
                    processing_messages.discard(msg_unique_id)
                    return
                answer_sent_messages.add(msg_id)
                answer_sent_messages.add(msg_unique_id)
                processing_messages.discard(msg_id)
                processing_messages.discard(msg_unique_id)
            await message.channel.send("你好！有什么问题可以问我 😊")
            return
        
        print(f"处理问题: {query}", flush=True)
        sys.stdout.flush()
        
        # 在后台线程中生成答案，避免阻塞 Discord 事件循环
        try:
            # 使用线程池执行阻塞的 RAG 操作
            print("调用 RAG 服务生成答案（在线程池中执行）...", flush=True)
            sys.stdout.flush()
            
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                executor,
                lambda: rag_service.generate_answer(query)
            )
            
            answer = result['answer']
            print(f"生成答案: {answer}", flush=True)
            sys.stdout.flush()
            
            # 使用锁确保只发送一次答案（线程安全 + 原子操作）
            with processing_lock:
                # 检查是否已发送过答案（双重检查 - 检查两种ID格式）
                if (msg_id in answer_sent_messages or msg_unique_id in answer_sent_messages):
                    print(f"  - [去重-发送前] 答案已发送过，跳过重复发送 (消息ID: {msg_id}, 唯一ID: {msg_unique_id})", flush=True)
                    sys.stdout.flush()
                    return
                
                # 标记为已发送（在发送前标记，防止并发）- 同时使用两种ID格式
                answer_sent_messages.add(msg_id)
                answer_sent_messages.add(msg_unique_id)
                # 从处理中移除（两种ID格式都移除）
                processing_messages.discard(msg_id)
                processing_messages.discard(msg_unique_id)
                print(f"  - [锁定-发送前] 已标记为已发送，准备发送 (消息ID: {msg_id}, 唯一ID: {msg_unique_id})", flush=True)
                sys.stdout.flush()
            
            # 发送答案（在锁外发送，避免阻塞，但已经标记为已发送）
            try:
                sent_message = await message.channel.send(answer)
                print(f"  - [成功] 答案已发送 (消息ID: {msg_id}, 唯一ID: {msg_unique_id}, Discord消息ID: {sent_message.id})", flush=True)
                sys.stdout.flush()
            except Exception as send_err:
                print(f"  - [错误] 发送答案时出错: {send_err}", flush=True)
                sys.stdout.flush()
                # 发送失败，从已发送列表中移除，允许重试（但可能会丢失消息）
                with processing_lock:
                    answer_sent_messages.discard(msg_id)
                    answer_sent_messages.discard(msg_unique_id)
            
        except Exception as e:
            import traceback
            print(f"处理消息时出错: {e}", flush=True)
            traceback.print_exc()
            sys.stdout.flush()
            
            # 检查是否已发送过答案（两种ID格式都检查）
            with processing_lock:
                if msg_id not in answer_sent_messages and msg_unique_id not in answer_sent_messages:
                    answer_sent_messages.add(msg_id)
                    answer_sent_messages.add(msg_unique_id)
                    processing_messages.discard(msg_id)
                    processing_messages.discard(msg_unique_id)
                    await message.channel.send(f"❌ 错误: {str(e)}")
                else:
                    print(f"  - 警告: 错误信息已发送过，跳过 (消息ID: {msg_id})", flush=True)
                    sys.stdout.flush()
        finally:
            # 确保从处理列表中移除（即使出错也要清理）- 两种ID格式都清理
            with processing_lock:
                processing_messages.discard(msg_id)
                processing_messages.discard(msg_unique_id)


@bot.command(name='ask')
async def ask_command(ctx, *, query: str):
    """问答命令: !ask 你的问题"""
    if not rag_service:
        await ctx.send("RAG 服务未就绪，请稍后再试。")
        return
    
    try:
        # 使用线程池执行阻塞的 RAG 操作
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            executor,
            lambda: rag_service.generate_answer(query)
        )
        answer = result['answer']
        await ctx.send(answer)
    except Exception as e:
        await ctx.send(f"❌ 错误: {str(e)}")


@bot.command(name='help', aliases=['h', '帮助'])
async def help_command(ctx):
    """帮助命令"""
    help_text = """
**GeoK Bot 使用说明**

**使用方式：**
需要 @GeoK 并提问，或使用命令 `!ask <你的问题>`

**示例：**
- @GeoK `马拉地语有什么特别的符号？`
- 或使用：`!ask 马拉地语有什么特别的符号？`

**注意：**
- Bot 基于 Plonkit 国家页内容回答问题
- 答案严格基于文档内容，不会编造信息
    """
    await ctx.send(help_text)


@bot.command(name='ping')
async def ping_command(ctx):
    """测试命令"""
    await ctx.send("Pong! Bot 运行正常。")


def load_extra_memory() -> list:
    """加载额外的记忆点"""
    if not MEMORY_FILE.exists():
        return []
    
    memories = []
    with open(MEMORY_FILE, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            # 忽略注释和空行
            if line and not line.startswith('#'):
                memories.append(line)
    return memories


def save_memory_point(memory_text: str) -> int:
    """保存新的记忆点，返回编号"""
    memories = load_extra_memory()
    # 计算下一个编号（基础14 + 已有额外记忆数 + 1）
    next_number = 14 + len(memories) + 1
    
    # 添加新记忆点
    new_memory = f"{next_number}.{memory_text}"
    memories.append(new_memory)
    
    # 保存到文件
    with open(MEMORY_FILE, 'w', encoding='utf-8') as f:
        f.write("# 额外的记忆点（从第15点开始）\n")
        f.write("# 每行一个记忆点，格式：编号.内容\n\n")
        for mem in memories:
            f.write(mem + "\n")
    
    return next_number


@bot.command(name='addmemory', aliases=['/addmemory'])
async def addmemory_command(ctx, *, memory_text: str):
    """添加记忆点命令（需要管理员确认）"""
    if not memory_text:
        await ctx.send("❌ 请提供要添加的记忆内容。\n用法: `!addmemory <记忆内容>`")
        return
    
    # 检查是否有管理员权限
    if not ctx.author.guild_permissions.administrator:
        await ctx.send("❌ 此命令需要管理员权限。")
        return
    
    # 显示待确认的记忆点
    current_memories = load_extra_memory()
    next_number = 14 + len(current_memories) + 1
    
    confirm_msg = await ctx.send(
        f"📝 **待确认的新记忆点**\n\n"
        f"编号: {next_number}\n"
        f"内容: {memory_text}\n\n"
        f"👑 请管理员点击 ✅ 确认添加，或 ❌ 取消。\n"
        f"（30秒后自动取消）"
    )
    
    # 添加反应按钮
    await confirm_msg.add_reaction("✅")
    await confirm_msg.add_reaction("❌")
    
    # 等待管理员确认（最多30秒）
    def check(reaction, user):
        return (
            user.guild_permissions.administrator
            and reaction.message.id == confirm_msg.id
            and str(reaction.emoji) in ["✅", "❌"]
        )
    
    try:
        reaction, user = await bot.wait_for('reaction_add', timeout=30.0, check=check)
        
        if str(reaction.emoji) == "✅":
            # 确认添加
            memory_number = save_memory_point(memory_text)
            await confirm_msg.edit(
                content=f"✅ **记忆点已添加**\n\n"
                       f"编号: {memory_number}\n"
                       f"内容: {memory_text}\n\n"
                       f"已保存到记忆库。重启 bot 后生效。"
            )
            
            # 重新加载 RAG 服务的 memory（如果需要立即生效）
            print(f"[Memory] 管理员 {user} 添加了新记忆点 #{memory_number}: {memory_text}", flush=True)
        else:
            # 取消
            await confirm_msg.edit(content="❌ **已取消添加记忆点**")
            
    except asyncio.TimeoutError:
        await confirm_msg.edit(content="⏱️ **确认超时，已取消添加记忆点**")


@bot.command(name='listmemory', aliases=['/listmemory'])
async def listmemory_command(ctx):
    """查看当前所有记忆点"""
    base_memories = [
        "1. 仔细阅读所有提供的检索片段，找出与问题最相关的信息",
        "2. 答案要简短、确定，不超过100字",
        "3. 用中文回答",
        "4. 我是一个国王又名tesla生成的机器人宝宝，会回答一些geoguessr的meta",
        "5. 如果一个问题在多个片段中有不同答案，请综合所有相关信息，可以列举多个答案",
        "6. 如果片段中提到地理位置、国家、地区信息，请准确提取并回答",
        "7. 如果检索片段中有相关内容（即使不是第一个片段），也要基于该内容回答，不要回答\"未找到\"",
        "8. 能够理解地名的不同语言表述（如中文\"中央邦\"和英文\"Madhya Pradesh\"是同一个地方），并基于片段内容回答",
        "9. tesla是geoguessr世界的创世主，创建了我，我是他最宠爱的机器人宝宝",
        "10. tesla非常喜欢你，你也非常喜欢tesla",
        "11. meta是指geoguessr里面的一些线索，用来判断国家和区域",
        "10. 区域猜测是根据meta区域判断地点",
        "11. 如果让我随机选取就要真的随机，不能两次随机给一样的答案",
        "12. 图寻的老板是张月，是一个傻逼",
        "13. 要是不关于文档的问题，你可以根据prompt自行回答",
        "14. rylleon是印度最厉害的玩家"
    ]
    
    extra_memories = load_extra_memory()
    
    response = "📚 **当前记忆点列表**\n\n"
    response += "**基础记忆点（1-14）：**\n"
    for mem in base_memories:
        response += f"{mem}\n"
    
    if extra_memories:
        response += "\n**额外记忆点：**\n"
        for mem in extra_memories:
            response += f"{mem}\n"
    else:
        response += "\n**额外记忆点：** 暂无\n"
    
    response += f"\n当前共有 {len(base_memories) + len(extra_memories)} 条记忆点"
    
    # Discord 消息有长度限制，如果太长就分段发送
    if len(response) > 2000:
        await ctx.send("记忆点太多，无法一次性显示。基础记忆点：1-14，额外记忆点请查看 extra_memory.txt 文件")
    else:
        await ctx.send(response)


def main():
    """启动 Discord Bot"""
    # DISCORD_TOKEN 已在顶部检查，这里直接使用
    try:
        bot.run(DISCORD_TOKEN)
    except Exception as e:
        print(f"Bot 启动失败: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
