"""批量下载HTML并提取所有国家数据"""
import json
import argparse
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
import time
import sys
import io
from download_and_extract import extract_from_html

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def download_html_selenium(url: str, output_file: str):
    """使用 Selenium 下载 HTML（支持 JavaScript 渲染）"""
    chrome_options = Options()
    chrome_options.add_argument('--headless')
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--lang=zh-CN')
    
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)
    
    try:
        driver.get(url)
        time.sleep(8)  # 等待页面加载
        
        html = driver.page_source
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html)
        
        return True
    except Exception as e:
        print(f"  下载失败: {e}")
        return False
    finally:
        driver.quit()

def process_country(country_info: dict, output_dir: Path, skip_existing: bool = False, progress_info: dict = None):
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
    html_file = Path(f"{country_name}.html")
    
    # 检查是否已存在
    if skip_existing and output_file.exists():
        try:
            print(f"  [跳过] {country_name}: 文件已存在", flush=True)
        except:
            pass
        return True
    
    # 输出当前处理的国家到进度文件
    if progress_info:
        try:
            with open('current_processing.txt', 'w', encoding='utf-8') as f:
                f.write(f"{country_name}\n{progress_info['current']}/{progress_info['total']}\n")
        except:
            pass
    
    # 使用日志文件而不是 stdout
    log_file = Path('batch_extract_status.log')
    
    def log_msg(msg):
        try:
            with open(log_file, 'a', encoding='utf-8') as f:
                f.write(f"[{time.strftime('%H:%M:%S')}] {msg}\n")
        except:
            pass
        try:
            print(msg, flush=True)
        except:
            pass
    
    try:
        log_msg(f"\n处理: {country_name}")
        log_msg(f"  URL: {country_url}")
        
        # 下载 HTML
        if not html_file.exists():
            log_msg(f"  下载 HTML...")
            if not download_html_selenium(country_url, str(html_file)):
                log_msg(f"  [失败] HTML 下载失败")
                return False
        else:
            log_msg(f"  使用已有 HTML 文件")
        
        # 提取数据
        log_msg(f"  解析 HTML...")
        records = extract_from_html(html_file, country_url, country_name)
        
        if records:
            # 保存为 JSONL
            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            from datetime import datetime
            with open(output_file, 'w', encoding='utf-8') as f:
                for record in records:
                    json_record = {
                        'id': f"yuque_{country_name}_html_{abs(hash(record['text'][:50])) % 100000}",
                        'url': country_url,
                        'country': country_name,
                        'section_path': [record['step']] + ([record['module']] if record.get('module') else []),
                        'text': record['text'],
                        'char_count': record['char_count'],
                        'captured_at': datetime.now().isoformat(),
                        'source': 'yuque_html'
                    }
                    f.write(json.dumps(json_record, ensure_ascii=False) + '\n')
            
            log_msg(f"  [成功] {len(records)} 条记录")
            
            return True
        else:
            log_msg(f"  [警告] 未提取到内容")
            return False
            
    except Exception as e:
        log_msg(f"  [失败] {e}")
        import traceback
        try:
            traceback.print_exc()
        except:
            pass
        return False

def main():
    parser = argparse.ArgumentParser(description='批量下载HTML并提取所有国家数据')
    parser.add_argument('--countries-file', type=str, 
                       default='plonkit_countries_complete.json',
                       help='国家列表 JSON 文件路径')
    parser.add_argument('--output-dir', type=str, default='data/raw', 
                       help='输出目录')
    parser.add_argument('--skip-existing', action='store_true', 
                       help='跳过已存在的文件')
    parser.add_argument('--start-from', type=int, default=0,
                       help='从第几个国家开始（用于断点续传）')
    
    args = parser.parse_args()
    
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 加载国家列表
    if not Path(args.countries_file).exists():
        print(f"错误: 国家列表文件不存在: {args.countries_file}")
        return
    
    with open(args.countries_file, 'r', encoding='utf-8') as f:
        countries = json.load(f)
    
    if not countries:
        print("错误: 未找到任何国家列表")
        return
    
    try:
        print("=" * 60)
        print(f"批量处理 Plonk It 国家文档")
        print("=" * 60)
        print(f"找到 {len(countries)} 个国家")
        print(f"从第 {args.start_from + 1} 个国家开始处理\n")
    except:
        pass
    
    success_count = 0
    failed_count = 0
    skipped_count = 0
    
    for i, country in enumerate(countries[args.start_from:], args.start_from + 1):
        try:
            print(f"[{i}/{len(countries)}]", end=' ', flush=True)
        except:
            pass
        
        progress_info = {'current': i, 'total': len(countries)}
        result = process_country(country, output_dir, args.skip_existing, progress_info)
        
        if result:
            if args.skip_existing and (output_dir / f"{country.get('name', 'unknown')}.jsonl").exists():
                skipped_count += 1
            else:
                success_count += 1
        else:
            failed_count += 1
        
        # 避免请求过快
        if i < len(countries):
            time.sleep(2)  # Selenium 需要更多时间
    
    try:
        print("\n" + "=" * 60)
        print("批量处理完成!")
        print(f"  成功: {success_count} 个国家")
        print(f"  失败: {failed_count} 个国家")
        if skipped_count > 0:
            print(f"  跳过: {skipped_count} 个国家（已存在）")
        print("=" * 60)
        
        print("\n接下来可以运行:")
        print("  python chunker.py --input-dir data/raw --output data/chunked.jsonl")
        print("  python indexer.py --input data/chunked.jsonl --output index/")
    except:
        pass

if __name__ == '__main__':
    main()

