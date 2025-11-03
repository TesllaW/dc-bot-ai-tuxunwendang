# Discord Bot 使用说明

## 启动 Bot

### 方式一：使用启动脚本（推荐）
双击运行 `start_discord_bot.bat`

**功能：**
- 自动检测并停止旧的 Bot 进程
- 启动新的 Bot 实例
- 防止多个 Bot 实例同时运行

### 方式二：命令行启动
```bash
python discord_bot.py
```

## 停止 Bot

### 方式一：使用停止脚本（推荐）
双击运行 `stop_discord_bot.bat`

**功能：**
- 查找并停止所有 Discord Bot 进程
- 显示进程信息

### 方式二：在 Bot 窗口中按 Ctrl+C
- 如果 Bot 运行在命令行窗口，按 `Ctrl+C` 停止

### 方式三：任务管理器
1. 打开任务管理器（Ctrl+Shift+Esc）
2. 找到 `python.exe` 进程
3. 右键 → 结束任务

## 常见问题

### Q: Bot 发送了多个重复的回答
**原因：** 可能有多个 Bot 实例在后台运行

**解决方法：**
1. 运行 `stop_discord_bot.bat` 停止所有 Bot 进程
2. 检查任务管理器确认没有残留进程
3. 重新运行 `start_discord_bot.bat` 启动单个实例

### Q: 关闭 bat 窗口后 Bot 还在运行
**原因：** 可能使用了 `pythonw.exe` 或进程在后台运行

**解决方法：**
1. 运行 `stop_discord_bot.bat` 停止所有进程
2. 使用 `start_discord_bot.bat` 启动（不是后台运行）

### Q: 如何检查是否有多个 Bot 进程在运行？
```bash
# 方法1：查看任务管理器中的 python.exe 进程数量
# 方法2：运行以下命令
wmic process where "CommandLine like '%%discord_bot.py%%'" get ProcessId,CommandLine
```

## 注意事项

1. **只运行一个 Bot 实例**：多个实例会导致重复回答
2. **使用启动脚本**：`start_discord_bot.bat` 会自动清理旧进程
3. **正确关闭**：使用 `stop_discord_bot.bat` 或 Ctrl+C，不要直接关闭窗口
4. **检查后台进程**：如果遇到问题，先检查是否有残留进程

