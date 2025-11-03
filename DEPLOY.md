# 部署到 GitHub

## 上传到 GitHub

### 1. 初始化 Git 仓库（如果还没有）

```bash
git init
```

### 2. 添加文件

```bash
git add .
```

### 3. 提交更改

```bash
git commit -m "Initial commit: GeoK Discord Bot with RAG"
```

### 4. 添加远程仓库

```bash
git remote add origin https://github.com/TesllaW/dc-bot-ai-tuxunwendang.git
```

### 5. 推送到 GitHub

```bash
git branch -M main
git push -u origin main
```

## 注意事项

- ✅ 所有 API key 已从代码中删除
- ✅ `.gitignore` 已配置，不会上传敏感信息
- ✅ 请确保设置环境变量后再运行
- ⚠️ `extra_memory.txt` 默认在 `.gitignore` 中，如需版本控制请修改

