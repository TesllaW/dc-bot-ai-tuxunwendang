"""批量处理 Plonk It 目录下的所有国家"""
import json
import argparse
from pathlib import Path
from yuque_scraper import YuqueScraper
import sys
import io

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# 常见国家列表（可以从 Yuque 目录中补充）
PLONKIT_COUNTRIES = [
    # 非洲
    {"name": "botswana", "chinese": "博茨瓦纳", "url": "https://www.yuque.com/chaofun/tuxun/botswana"},
    {"name": "egypt", "chinese": "埃及", "url": "https://www.yuque.com/chaofun/tuxun/egypt"},
    # 可以继续添加其他国家
]

def load_countries_from_file(file_path: str = None):
    """从文件加载国家列表"""
    countries = []
    
    if file_path and Path(file_path).exists():
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                for item in data:
                    if isinstance(item, dict):
                        name = item.get('name', '').lower()
                        url = item.get('url', '')
                        # 清理无效项
                        if name and 'share.php' not in url and 'plonkit' not in name:
                            # 从 URL 提取国家名
                            if 'yuque.com' in url:
                                parts = url.rstrip('/').split('/')
                                if len(parts) > 0:
                                    country_slug = parts[-1]
                                    if country_slug and country_slug != 'botswana':
                                        countries.append({
                                            'name': country_slug,
                                            'url': url
                                        })
        except Exception as e:
            print(f"加载文件失败: {e}")
    
    # 如果没有从文件加载到，使用默认列表
    if not countries:
        countries = PLONKIT_COUNTRIES
    
    return countries

def normalize_country_name(name: str) -> str:
    """标准化国家名（用于文件名）"""
    # 移除中文
    import re
    name = re.sub(r'[\u4e00-\u9fff]+', '', name).strip()
    # 转为小写，移除特殊字符
    name = name.lower().replace(' ', '_').replace('-', '_')
    return name

def process_country(scraper: YuqueScraper, country_info: dict, output_dir: Path, skip_existing: bool = False):
    """处理单个国家"""
    country_name = country_info.get('name', 'unknown')
    country_url = country_info.get('url', '')
    
    if not country_url:
        try:
            print(f"  [跳过] {country_name}: 无 URL", flush=True)
        except:
            pass
        return False
    
    output_file = output_dir / f"{country_name}.jsonl"
    
    # 检查是否已存在
    if skip_existing and output_file.exists():
        try:
            print(f"  [跳过] {country_name}: 文件已存在", flush=True)
        except:
            pass
        return True
    
    try:
        try:
            print(f"\n处理: {country_name}", flush=True)
            print(f"  URL: {country_url}", flush=True)
        except:
            pass
        
        records = scraper.scrape_yuque_page(country_url, country_name)
        
        if records:
            scraper.save_records(records, output_file)
            try:
                print(f"  [成功] {len(records)} 条记录", flush=True)
            except:
                pass
            return True
        else:
            try:
                print(f"  [警告] 未提取到内容", flush=True)
            except:
                pass
            return False
            
    except Exception as e:
        try:
            print(f"  [失败] {e}", flush=True)
        except:
            pass
        import traceback
        traceback.print_exc()
        return False

def main():
    parser = argparse.ArgumentParser(description='批量处理 Plonk It 目录下的所有国家')
    parser.add_argument('--countries-file', type=str, help='国家列表 JSON 文件路径')
    parser.add_argument('--output-dir', type=str, default='data/raw', help='输出目录')
    parser.add_argument('--skip-existing', action='store_true', help='跳过已存在的文件')
    parser.add_argument('--countries', type=str, nargs='+', help='手动指定要处理的国家名（从URL中提取）')
    
    args = parser.parse_args()
    
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 加载国家列表
    countries = []
    
    if args.countries:
        # 从命令行参数构建国家列表
        base_url = "https://www.yuque.com/chaofun/tuxun"
        for country_name in args.countries:
            countries.append({
                'name': country_name,
                'url': f"{base_url}/{country_name}"
            })
    else:
        # 从文件或默认列表加载
        countries = load_countries_from_file(args.countries_file)
    
    if not countries:
        print("错误: 未找到任何国家列表")
        print("请使用 --countries 参数手动指定，或提供 --countries-file 文件")
        return
    
    try:
        print("=" * 60)
        print(f"批量处理 Plonk It 国家文档")
        print("=" * 60)
        print(f"找到 {len(countries)} 个国家:")
        for i, country in enumerate(countries, 1):
            print(f"  {i}. {country.get('name', 'unknown')} - {country.get('url', '')}")
        print()
    except:
        # 如果 stdout 有问题，直接输出到文件
        pass
    
    scraper = YuqueScraper(rate_limit=1.5)  # 稍微降低频率
    
    success_count = 0
    failed_count = 0
    skipped_count = 0
    
    for i, country in enumerate(countries, 1):
        try:
            print(f"[{i}/{len(countries)}]", end=' ', flush=True)
        except:
            sys.stdout = open('batch_process_output.log', 'a', encoding='utf-8')
            print(f"[{i}/{len(countries)}]", end=' ', flush=True)
        result = process_country(scraper, country, output_dir, args.skip_existing)
        
        if result:
            if args.skip_existing and (output_dir / f"{country.get('name', 'unknown')}.jsonl").exists():
                skipped_count += 1
            else:
                success_count += 1
        else:
            failed_count += 1
        
        # 避免请求过快
        import time
        if i < len(countries):
            time.sleep(1)
    
    try:
        print("\n" + "=" * 60)
        print("批量处理完成!")
        print(f"  成功: {success_count} 个国家")
        print(f"  失败: {failed_count} 个国家")
        if skipped_count > 0:
            print(f"  跳过: {skipped_count} 个国家（已存在）")
        print("=" * 60)
    except:
        pass
    
    print("\n接下来可以运行:")
    print("  python chunker.py --input-dir data/raw --output data/chunked.jsonl")
    print("  python indexer.py --input data/chunked.jsonl --output index/")

if __name__ == '__main__':
    main()

