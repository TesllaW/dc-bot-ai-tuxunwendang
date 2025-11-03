"""优化的批量处理（无输出、高性能）"""
import json
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
from webdriver_manager.chrome import ChromeDriverManager
import time
import sys
from download_and_extract import extract_from_html
from datetime import datetime

import os

driver = None

def init_driver():
    """初始化并复用 Chrome driver（高性能配置）"""
    global driver
    if driver is None:
        chrome_options = Options()
        chrome_options.add_argument('--headless=new')  # 使用新的 headless 模式
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--disable-extensions')
        chrome_options.add_argument('--disable-logging')
        chrome_options.add_argument('--disable-software-rasterizer')
        chrome_options.add_argument('--disable-images')  # 不加载图片，加速
        chrome_options.add_argument('--blink-settings=imagesEnabled=false')
        chrome_options.add_experimental_option('excludeSwitches', ['enable-logging'])
        
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        driver.set_page_load_timeout(30)  # 30秒超时
    return driver

def download_html_optimized(url: str, output_file: str):
    """优化的HTML下载（使用 WebDriverWait，减少等待）"""
    d = init_driver()
    try:
        d.get(url)
        
        # 使用 WebDriverWait 等待主要内容加载（最多3秒）
        try:
            WebDriverWait(d, 3).until(
                lambda driver: driver.execute_script('return document.readyState') == 'complete'
            )
        except TimeoutException:
            pass  # 如果3秒内未完成，继续（已有内容可能已足够）
        
        # 额外等待少量时间确保动态内容加载（减少到2秒）
        time.sleep(2)
        
        html = d.page_source
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html)
        
        return True
    except Exception:
        return False

def process_country(country_info: dict, output_dir: Path, index: int, total: int):
    """处理单个国家"""
    country_name = country_info.get('name', 'unknown')
    country_url = country_info.get('url', '')
    
    if not country_url:
        return False
    
    output_file = output_dir / f"{country_name}.jsonl"
    html_file = Path(f"{country_name}.html")
    
    # 更新进度文件（静默）
    try:
        with open('current_processing.txt', 'w', encoding='utf-8') as f:
            f.write(f"{country_name}\n{index}/{total}\n")
    except:
        pass
    
    try:
        # 下载 HTML
        if not html_file.exists():
            if not download_html_optimized(country_url, str(html_file)):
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
        
        # 清理 HTML
        try:
            html_file.unlink()
        except:
            pass
        
        return True
    except Exception:
        return False

def main():
    # 静默模式：将输出重定向
    try:
        if sys.platform == 'win32':
            sys.stdout = open('nul', 'w')
            sys.stderr = open('nul', 'w')
        else:
            sys.stdout = open('/dev/null', 'w')
            sys.stderr = open('/dev/null', 'w')
    except:
        pass
    
    with open('plonkit_countries_complete.json', 'r', encoding='utf-8') as f:
        countries = json.load(f)
    
    output_dir = Path('data/raw')
    
    success = 0
    failed = 0
    
    # 初始化 driver
    try:
        init_driver()
        
        for i, country in enumerate(countries, 1):
            country_name = country.get('name', 'unknown')
            
            # 只更新进度文件，不打印
            try:
                with open('current_processing.txt', 'w', encoding='utf-8') as f:
                    f.write(f"{country_name}\n{i}/{len(countries)}\n")
            except:
                pass
            
            result = process_country(country, output_dir, i, len(countries))
            
            if result:
                success += 1
            else:
                failed += 1
            
            # 最小延迟
            if i < len(countries):
                time.sleep(0.3)
    finally:
        global driver
        if driver:
            try:
                driver.quit()
            except:
                pass
    
    # 保存结果
    try:
        with open('batch_result.txt', 'w', encoding='utf-8') as f:
            f.write(f"完成: 成功 {success}, 失败 {failed}\n")
    except:
        pass

if __name__ == '__main__':
    main()

