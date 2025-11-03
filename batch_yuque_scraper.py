"""批量处理语雀页面数据"""
import json
import argparse
from pathlib import Path
from yuque_scraper import YuqueScraper
import sys
import io

# 注意: 不在这里修改stdout，避免影响argparse的help输出


def load_urls_from_file(file_path: Path) -> dict:
    """从文件加载URL列表（JSON格式或文本格式）"""
    urls = {}
    
    if file_path.suffix == '.json':
        # JSON格式: {"country_name": "url", ...}
        with open(file_path, 'r', encoding='utf-8') as f:
            urls = json.load(f)
    else:
        # 文本格式: 每行 "country_name|url" 或 "url"（国家名从URL提取）
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                
                if '|' in line:
                    # 格式: country_name|url
                    parts = line.split('|', 1)
                    country = parts[0].strip()
                    url = parts[1].strip()
                    urls[country] = url
                else:
                    # 格式: url（从URL提取国家名）
                    url = line.strip()
                    # 从URL提取国家名（例如：.../botswana -> botswana）
                    country = url.rstrip('/').split('/')[-1]
                    urls[country] = url
    
    return urls


def main():
    parser = argparse.ArgumentParser(description='批量抓取语雀页面数据')
    parser.add_argument(
        '--urls-file',
        type=Path,
        help='包含URL列表的文件（JSON或文本格式）'
    )
    parser.add_argument(
        '--urls',
        nargs='+',
        help='URL列表（空格分隔），格式: country1:url1 country2:url2 或直接URL（从URL提取国家名）'
    )
    parser.add_argument(
        '--output-dir',
        default='data/raw',
        help='输出目录（默认: data/raw）'
    )
    parser.add_argument(
        '--skip-existing',
        action='store_true',
        help='跳过已存在的文件'
    )
    
    args = parser.parse_args()
    output_dir = Path(args.output_dir)
    
    # 确定要处理的URL列表
    urls = {}
    
    if args.urls_file:
        if not args.urls_file.exists():
            print(f"错误: 文件不存在: {args.urls_file}")
            return
        urls = load_urls_from_file(args.urls_file)
        print(f"从文件加载了 {len(urls)} 个URL")
    elif args.urls:
        # 从命令行参数解析
        for item in args.urls:
            if ':' in item:
                # 格式: country:url
                country, url = item.split(':', 1)
                urls[country.strip()] = url.strip()
            else:
                # 直接URL，从URL提取国家名
                url = item.strip()
                country = url.rstrip('/').split('/')[-1]
                urls[country] = url
    else:
        print("错误: 请提供 --urls-file 或 --urls 参数")
        parser.print_help()
        return
    
    if not urls:
        print("错误: 没有找到要处理的URL")
        return
    
    scraper = YuqueScraper()
    
    total = len(urls)
    success = 0
    failed = 0
    
    print(f"\n开始批量处理 {total} 个语雀页面...\n")
    print("=" * 60)
    
    for i, (country, url) in enumerate(urls.items(), 1):
        country_slug = country.lower().replace(' ', '-')
        output_path = output_dir / f"{country_slug}.jsonl"
        
        # 跳过已存在的文件
        if args.skip_existing and output_path.exists():
            print(f"[{i}/{total}] 跳过: {country} (文件已存在)")
            continue
        
        try:
            print(f"\n[{i}/{total}] 处理: {country}")
            print(f"  URL: {url}")
            
            records = scraper.scrape_yuque_page(url, country_slug)
            
            if records:
                scraper.save_records(records, output_path)
                print(f"  [成功] 保存了 {len(records)} 个片段")
                success += 1
            else:
                print(f"  [警告] 未提取到内容")
                failed += 1
        except Exception as e:
            print(f"  [失败] {e}")
            failed += 1
            import traceback
            traceback.print_exc()
            continue
    
    print("\n" + "=" * 60)
    print(f"批量处理完成！")
    print(f"  成功: {success} 个")
    print(f"  失败: {failed} 个")
    print(f"  总计: {total} 个")
    print("=" * 60)


if __name__ == '__main__':
    main()

