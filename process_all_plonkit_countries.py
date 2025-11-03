"""批量处理所有 Plonk It 国家 - 支持手动国家列表"""
import json
import sys
import io
from pathlib import Path
from yuque_scraper import YuqueScraper
import time

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# 基于已知的 Plonk It 国家列表（常见国家）
COMMON_PLONKIT_COUNTRIES = [
    # 非洲
    "botswana", "egypt", "eswatini", "ghana", "kenya", "lesotho", 
    "morocco", "namibia", "south-africa", "tunisia",
    # 亚洲
    "bangladesh", "bhutan", "cambodia", "india", "indonesia", "japan",
    "laos", "malaysia", "mongolia", "myanmar", "nepal", "pakistan",
    "philippines", "singapore", "sri-lanka", "thailand", "vietnam",
    # 欧洲
    "albania", "andorra", "austria", "belarus", "belgium", "bulgaria",
    "croatia", "czech-republic", "denmark", "estonia", "finland", "france",
    "germany", "greece", "hungary", "iceland", "ireland", "italy",
    "latvia", "liechtenstein", "lithuania", "luxembourg", "malta",
    "monaco", "netherlands", "norway", "poland", "portugal", "romania",
    "russia", "san-marino", "slovakia", "slovenia", "spain", "sweden",
    "switzerland", "ukraine", "united-kingdom",
    # 美洲
    "argentina", "bolivia", "brazil", "canada", "chile", "colombia",
    "costa-rica", "dominican-republic", "ecuador", "guatemala", "mexico",
    "panama", "paraguay", "peru", "uruguay", "usa",
    # 大洋洲
    "australia", "new-zealand", "fiji",
    # 特殊地区/岛屿
    "antarctica", "falkland-islands", "greenland"
]

def create_country_list_file(countries, filename='plonkit_countries_manual.json'):
    """创建国家列表文件"""
    country_list = []
    for country in countries:
        country_list.append({
            'name': country,
            'url': f"https://www.yuque.com/chaofun/tuxun/{country}"
        })
    
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(country_list, f, ensure_ascii=False, indent=2)
    
    # 返回文件名，让调用者打印
    return filename

def load_countries_from_file(filename):
    """从文件加载国家列表"""
    if not Path(filename).exists():
        return []
    
    with open(filename, 'r', encoding='utf-8') as f:
        return json.load(f)

def process_countries(countries_list, output_dir='data/raw', skip_existing=True):
    """批量处理国家"""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    scraper = YuqueScraper(rate_limit=1.5)
    
    success = 0
    failed = 0
    skipped = 0
    
    print(f"\n开始处理 {len(countries_list)} 个国家...\n")
    
    for i, country_info in enumerate(countries_list, 1):
        country_name = country_info.get('name', 'unknown')
        country_url = country_info.get('url', f"https://www.yuque.com/chaofun/tuxun/{country_name}")
        
        output_file = output_path / f"{country_name}.jsonl"
        
        if skip_existing and output_file.exists():
            print(f"[{i}/{len(countries_list)}] 跳过: {country_name} (已存在)")
            skipped += 1
            continue
        
        try:
            print(f"[{i}/{len(countries_list)}] 处理: {country_name}")
            records = scraper.scrape_yuque_page(country_url, country_name)
            
            if records:
                scraper.save_records(records, output_file)
                print(f"  ✓ 成功: {len(records)} 条记录")
                success += 1
            else:
                print(f"  ✗ 警告: 未提取到内容")
                failed += 1
            
            # 避免请求过快
            if i < len(countries_list):
                time.sleep(1)
                
        except Exception as e:
            print(f"  ✗ 失败: {e}")
            failed += 1
    
    print(f"\n{'='*60}")
    print(f"批量处理完成!")
    print(f"  成功: {success} 个")
    print(f"  失败: {failed} 个")
    if skipped > 0:
        print(f"  跳过: {skipped} 个（已存在）")
    print(f"{'='*60}\n")
    
    return success, failed, skipped

def main():
    import argparse
    parser = argparse.ArgumentParser(description='批量处理 Plonk It 国家')
    parser.add_argument('--create-list', action='store_true', 
                       help='创建包含常见国家的列表文件')
    parser.add_argument('--countries-file', type=str, 
                       default='plonkit_countries_manual.json',
                       help='国家列表 JSON 文件')
    parser.add_argument('--output-dir', type=str, default='data/raw',
                       help='输出目录')
    parser.add_argument('--skip-existing', action='store_true', default=True,
                       help='跳过已存在的文件')
    parser.add_argument('--countries', type=str, nargs='+',
                       help='手动指定国家列表（覆盖文件）')
    
    args = parser.parse_args()
    
    # 如果要求创建列表文件
    if args.create_list:
        filename = create_country_list_file(COMMON_PLONKIT_COUNTRIES)
        sys.stdout.buffer.write(f"\n已创建包含 {len(COMMON_PLONKIT_COUNTRIES)} 个国家的列表文件\n".encode('utf-8'))
        sys.stdout.buffer.write(f"你可以编辑 {filename} 来添加或删除国家\n".encode('utf-8'))
        sys.stdout.buffer.write(f"然后运行: python process_all_plonkit_countries.py --countries-file {filename}\n".encode('utf-8'))
        sys.stdout.buffer.flush()
        return
    
    # 加载国家列表
    if args.countries:
        countries_list = [{'name': c, 'url': f"https://www.yuque.com/chaofun/tuxun/{c}"} 
                         for c in args.countries]
    else:
        countries_list = load_countries_from_file(args.countries_file)
        
        if not countries_list:
            print(f"未找到国家列表文件: {args.countries_file}")
            print("\n你可以:")
            print(f"  1. 运行 --create-list 创建包含常见国家的列表文件")
            print(f"  2. 手动创建 {args.countries_file} 文件，格式:")
            print('     [{"name": "botswana", "url": "https://www.yuque.com/chaofun/tuxun/botswana"}, ...]')
            return
    
    # 批量处理
    process_countries(countries_list, args.output_dir, args.skip_existing)
    
    print("处理完成后，运行:")
    print("  python chunker.py --input-dir data/raw --output data/chunked.jsonl")
    print("  python indexer.py --input data/chunked.jsonl --output index/")

if __name__ == '__main__':
    main()

