"""快速批量处理所有国家（从头开始，强制重新处理）"""
import json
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

# 复用 Chrome driver（避免每次重启）
driver = None

def init_driver():
    """初始化并复用 Chrome driver"""
    global driver
    if driver is None:
        chrome_options = Options()
        chrome_options.add_argument('--headless')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--lang=zh-CN')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--disable-extensions')
        
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
    return driver

def download_html_fast(url: str, output_file: str):
    """快速下载 HTML（复用 driver，减少等待时间）"""
    d = init_driver()
    try:
        d.get(url)
        time.sleep(5)  # 减少等待时间：8秒 -> 5秒
        
        html = d.page_source
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html)
        
        return True
    except Exception as e:
        return False

def process_country(country_info: dict, output_dir: Path, index: int, total: int):
    """处理单个国家"""
    country_name = country_info.get('name', 'unknown')
    country_url = country_info.get('url', '')
    
    if not country_url:
        return False
    
    output_file = output_dir / f"{country_name}.jsonl"
    html_file = Path(f"{country_name}.html")
    
    # 更新进度
    try:
        with open('current_processing.txt', 'w', encoding='utf-8') as f:
            f.write(f"{country_name}\n{index}/{total}\n")
    except:
        pass
    
    try:
        # 下载 HTML（如果不存在）
        if not html_file.exists():
            if not download_html_fast(country_url, str(html_file)):
                return False
        
        # 提取数据
        records = extract_from_html(html_file, country_url, country_name)
        
        if not records:
            return False
        
        # 保存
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
        
        return True
    except Exception as e:
        return False

def main():
    with open('plonkit_countries_complete.json', 'r', encoding='utf-8') as f:
        countries = json.load(f)
    
    output_dir = Path('data/raw')
    
    print(f"开始处理所有 {len(countries)} 个国家（从头开始，强制重新处理）\n")
    
    success = 0
    failed = 0
    
    # 初始化 driver
    init_driver()
    
    try:
        for i, country in enumerate(countries, 1):
            country_name = country.get('name', 'unknown')
            
            print(f"[{i}/{len(countries)}] {country_name}...", end=' ', flush=True)
            
            result = process_country(country, output_dir, i, len(countries))
            
            if result:
                success += 1
                print("✓")
            else:
                failed += 1
                print("✗")
            
            # 只在国家之间短暂延迟（0.5秒）
            if i < len(countries):
                time.sleep(0.5)
    finally:
        # 关闭 driver
        global driver
        if driver:
            driver.quit()
    
    print(f"\n完成: 成功 {success}, 失败 {failed}")

if __name__ == '__main__':
    main()

