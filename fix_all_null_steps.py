"""修复所有有 null 步骤的文件"""
import json
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
import time
import sys
import os
from download_and_extract import extract_from_html
from datetime import datetime

# 静默输出
if sys.platform == 'win32':
    try:
        sys.stdout = open('nul', 'w')
        sys.stderr = open('nul', 'w')
    except:
        pass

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

def has_null_step(jsonl_file):
    """检查文件是否有 null 步骤"""
    try:
        with open(jsonl_file, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    record = json.loads(line.strip())
                    section_path = record.get('section_path', [])
                    if section_path and None in section_path:
                        return True
    except:
        pass
    return False

def fix_file(country_name):
    jsonl_file = Path(f'data/raw/{country_name}.jsonl')
    html_file = Path(f'{country_name}.html')
    
    if not jsonl_file.exists():
        return False, "文件不存在"
    
    if not has_null_step(jsonl_file):
        return True, "无需修复"
    
    url = load_country_url(country_name)
    
    # 下载 HTML
    if not html_file.exists():
        if not download_html(url, str(html_file)):
            return False, "HTML 下载失败"
    
    # 重新提取
    records = extract_from_html(html_file, url, country_name)
    
    if not records:
        return False, "提取失败"
    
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
    
    return True, f"{len(records)} 条记录"

if __name__ == '__main__':
    # 找出所有有 null 步骤的文件
    null_files = []
    all_files = Path('data/raw').glob('*.jsonl')
    for f in all_files:
        if f.name not in ['plonkit_guide_intro.jsonl', 'tuxun_intro.jsonl']:
            if has_null_step(f):
                null_files.append(f.stem)
    
    print(f"找到 {len(null_files)} 个需要修复的文件\n")
    
    success = 0
    failed = 0
    
    try:
        init_driver()
        
        for i, country_name in enumerate(null_files, 1):
            # 更新进度
            try:
                with open('current_processing.txt', 'w', encoding='utf-8') as f:
                    f.write(f"{country_name}\n{i}/{len(null_files)}\n")
            except:
                pass
            
            result, msg = fix_file(country_name)
            
            if result:
                if "无需修复" not in msg:
                    success += 1
            else:
                failed += 1
            
            time.sleep(1)
    finally:
        if driver:
            try:
                driver.quit()
            except:
                pass
    
    try:
        with open('fix_result.txt', 'w', encoding='utf-8') as f:
            f.write(f"完成: 成功 {success}, 失败 {failed}\n")
    except:
        pass

