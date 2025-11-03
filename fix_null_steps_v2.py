"""修复所有 section_path 包含 null 的文件（重新下载HTML）"""
import json
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
import time
from download_and_extract import extract_from_html
from datetime import datetime

files_to_fix = [
    'reunion', 'pitcairn-islands', 'guam', 'antarctica', 'iraq', 
    'united-states', 'switzerland', 'serbia', 'sao-tome-and-principe',
    'rwanda', 'romania', 'philippines', 'norway', 'nigeria', 'namibia',
    'luxembourg', 'lesotho', 'lebanon', 'greece', 'denmark', 'canada', 'belgium'
]

driver = None

def init_driver():
    global driver
    if driver is None:
        chrome_options = Options()
        chrome_options.add_argument('--headless=new')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--disable-images')
        chrome_options.add_argument('--blink-settings=imagesEnabled=false')
        
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        driver.set_page_load_timeout(30)
    return driver

def download_html(url, output_file):
    d = init_driver()
    try:
        d.get(url)
        time.sleep(5)
        html = d.page_source
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html)
        return True
    except:
        return False

def load_country_url(country_name):
    with open('plonkit_countries_complete.json', 'r', encoding='utf-8') as f:
        countries = json.load(f)
    for country in countries:
        if country.get('name') == country_name:
            return country.get('url', '')
    return f"https://www.yuque.com/chaofun/tuxun/{country_name}"

def fix_file(country_name):
    jsonl_file = Path(f'data/raw/{country_name}.jsonl')
    html_file = Path(f'{country_name}.html')
    url = load_country_url(country_name)
    
    # 下载 HTML
    if not html_file.exists():
        if not download_html(url, str(html_file)):
            return False
    
    # 重新提取
    records = extract_from_html(html_file, url, country_name)
    
    if not records:
        return False
    
    # 保存
    with open(jsonl_file, 'w', encoding='utf-8') as f:
        for record in records:
            json_record = {
                'id': f"yuque_{country_name}_html_{abs(hash(record['text'][:50])) % 100000}",
                'url': url,
                'country': country_name,
                'section_path': [record['step']] + ([record['module']] if record.get('module') else []),
                'text': record['text'],
                'char_count': record['char_count'],
                'captured_at': datetime.now().isoformat(),
                'source': 'yuque_html'
            }
            f.write(json.dumps(json_record, ensure_ascii=False) + '\n')
    
    # 清理 HTML
    try:
        html_file.unlink()
    except:
        pass
    
    return True

if __name__ == '__main__':
    print(f"修复 {len(files_to_fix)} 个文件...\n")
    
    success = 0
    failed = 0
    
    try:
        init_driver()
        
        for country_name in files_to_fix:
            print(f"处理: {country_name}...", end=' ', flush=True)
            if fix_file(country_name):
                success += 1
                print("✓")
            else:
                failed += 1
                print("✗")
            time.sleep(1)
    finally:
        if driver:
            driver.quit()
    
    print(f"\n完成: 成功 {success}, 失败 {failed}")

