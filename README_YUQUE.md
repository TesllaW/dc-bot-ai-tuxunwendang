# 语雀数据批量处理指南

## 快速开始

### 1. 安装依赖

```bash
# 方法1: 使用批处理脚本（Windows）
setup_yuque_batch.bat

# 方法2: 手动安装
pip install selenium webdriver-manager
```

### 2. 准备URL列表

创建URL列表文件，有两种格式：

#### 格式1: 文本文件 (`yuque_urls.txt`)
```
# 语雀URL列表
# 格式: 国家名|URL 或直接写URL

botswana|https://www.yuque.com/chaofun/tuxun/botswana
country2|https://www.yuque.com/chaofun/tuxun/country2
```

#### 格式2: JSON文件 (`yuque_urls.json`)
```json
{
  "botswana": "https://www.yuque.com/chaofun/tuxun/botswana",
  "country2": "https://www.yuque.com/chaofun/tuxun/country2"
}
```

### 3. 运行批量处理

```bash
# 从文本文件读取
python batch_yuque_scraper.py --urls-file yuque_urls.txt

# 从JSON文件读取
python batch_yuque_scraper.py --urls-file yuque_urls.json

# 跳过已存在的文件（断点续传）
python batch_yuque_scraper.py --urls-file yuque_urls.txt --skip-existing
```

### 4. 处理数据

抓取完成后，数据保存在 `data/raw/` 目录，然后：

```bash
# 清洗与分块
python chunker.py --input-dir data/raw --output data/chunked.jsonl

# 构建索引
python indexer.py --input data/chunked.jsonl --output index/
```

## 注意事项

1. **需要Chrome浏览器**: Selenium需要Chrome浏览器，`webdriver-manager`会自动管理驱动
2. **速率限制**: 脚本已内置速率限制（1秒/请求），避免被封
3. **断点续传**: 使用 `--skip-existing` 可以跳过已处理的文件，方便断点续传
4. **错误处理**: 如果某个页面失败，会继续处理下一个，所有错误会记录在输出中

## 故障排除

### Chrome驱动问题

如果遇到Chrome驱动错误：
1. 确保已安装Chrome浏览器
2. 安装 `webdriver-manager`: `pip install webdriver-manager`
3. 它会自动下载匹配的ChromeDriver

### 无法提取内容

如果某个页面无法提取内容：
1. 检查页面是否需要登录
2. 尝试手动访问URL确认页面可访问
3. 可以导出为Markdown/HTML，使用 `process_yuque_local.py` 处理

## 文件说明

- `yuque_scraper.py` - 单个页面抓取器（支持Selenium）
- `batch_yuque_scraper.py` - 批量处理脚本
- `process_yuque_local.py` - 处理本地导出的文档（备用方案）
- `yuque_urls.txt` - URL列表模板（文本格式）
- `yuque_urls.json` - URL列表模板（JSON格式）

