"""修复并批量处理所有国家（从头开始，重新处理所有文件）"""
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
from datetime import datetime

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def is_file_format_correct(jsonl_file: Path) -> bool:
    """检查文件格式是否正确（有步骤和模块结构）"""
    if not jsonl_file.exists():
        return False
    
    try:
        with open(jsonl_file, 'r', encoding='utf-8') as f:
            lines = f.readlines()
            if len(lines) < 2:
                return False
            
            # 检查前几行是否有正确的 section_path 结构
            for line in lines[:3]:
                if line.strip():
                    record = json.loads(line.strip())
                    section_path = record.get('section_path', [])
                    # 正确的格式应该有步骤（不是空数组，且第一条有步骤名称）
                    if section_path and len(section_path) > 0:
                        # 检查是否包含"步"或"部分"
                        first_path = section_path[0] if section_path else ''
                        if '步' in first_path or '部分' in first_path:
                            return True
        return False
    except:
        return False

def download_html_selenium(url: str, output_file: str):
    """使用 Selenium 下载 HTML"""
    chrome_options = Options()
    chrome_options.add_argument('--headless')
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--lang=zh-CN')
    
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)
    
    try:
        driver.get(url)
        time.sleep(8)
        
        html = driver.page_source
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html)
        
        return True
    except Exception as e:
        return False
    finally:
        driver.quit()

def process_country(country_info: dict, output_dir: Path, force_reprocess: bool = False):
    """处理单个国家"""
    country_name = country_info.get('name', 'unknown')
    country_url = country_info.get('url', '')
    
    if not country_url:
        return False, "无 URL"
    
    output_file = output_dir / f"{country_name}.jsonl"
    html_file = Path(f"{country_name}.html")
    
    # 检查文件格式
    if not force_reprocess and output_file.exists():
        if is_file_format_correct(output_file):
            return True, "格式正确，跳过"
    
    # 下载 HTML
    if not html_file.exists():
        if not download_html_selenium(country_url, str(html_file)):
            return False, "HTML 下载失败"
    
    # 提取数据
    records = extract_from_html(html_file, country_url, country_name)
    
    if not records:
        return False, "未提取到内容"
    
    # 保存为 JSONL
    output_file.parent.mkdir(parents=True, exist_ok=True)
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
    
    # 清理 HTML 文件
    try:
        html_file.unlink()
    except:
        pass
    
    return True, f"{len(records)} 条记录"

def main():
    parser = argparse.ArgumentParser(description='修复并批量处理所有国家')
    parser.add_argument('--countries-file', type=str, 
                       default='plonkit_countries_complete.json')
    parser.add_argument('--output-dir', type=str, default='data/raw')
    parser.add_argument('--force', action='store_true',
                       help='强制重新处理所有文件（包括格式正确的）')
    parser.add_argument('--start-from', type=int, default=0)
    
    args = parser.parse_args()
    
    output_dir = Path(args.output_dir)
    
    # 加载国家列表
    with open(args.countries_file, 'r', encoding='utf-8') as f:
        countries = json.load(f)
    
    print(f"开始处理 {len(countries)} 个国家\n")
    
    success = 0
    failed = 0
    skipped = 0
    
    for i, country in enumerate(countries[args.start_from:], args.start_from + 1):
        country_name = country.get('name', 'unknown')
        
        # 更新进度文件
        try:
            with open('current_processing.txt', 'w', encoding='utf-8') as f:
                f.write(f"{country_name}\n{i}/{len(countries)}\n")
        except:
            pass
        
        print(f"[{i}/{len(countries)}] {country_name}...", end=' ', flush=True)
        
        result, msg = process_country(country, output_dir, args.force)
        
        if result:
            if "跳过" in msg:
                skipped += 1
                print(f"跳过 ({msg})")
            else:
                success += 1
                print(f"成功 ({msg})")
        else:
            failed += 1
            print(f"失败 ({msg})")
        
        # 避免过快
        if i < len(countries):
            time.sleep(1)
    
    print(f"\n完成: 成功 {success}, 跳过 {skipped}, 失败 {failed}")

if __name__ == '__main__':
    main()

