"""从 Yuque 页面提取 Plonk It 目录下的所有国家"""
import requests
from bs4 import BeautifulSoup
import json
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager
import time
import re
import sys
import io

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def get_countries_with_selenium(url: str):
    """使用 Selenium 获取完整目录"""
    countries = []
    
    chrome_options = Options()
    # chrome_options.add_argument('--headless')  # 先不用 headless，方便调试
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--lang=zh-CN')
    
    try:
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        
        print(f"访问页面: {url}")
        driver.get(url)
        
        # 等待页面加载
        print("等待页面加载...")
        time.sleep(8)
        
        # 尝试查找目录侧边栏
        # Yuque 的目录可能在多个位置
        toc_selectors = [
            '.sidebar-nav',
            '.ne-sidebar',
            '.ne-navigation',
            '[class*="sidebar"]',
            '[class*="catalog"]',
            '[class*="toc"]',
            '.outline'
        ]
        
        toc_html = None
        for selector in toc_selectors:
            try:
                elements = driver.find_elements(By.CSS_SELECTOR, selector)
                for elem in elements:
                    html = elem.get_attribute('innerHTML')
                    if html and ('plonkit' in html.lower() or '亚洲' in html or '非洲' in html):
                        toc_html = html
                        print(f"找到目录元素: {selector}")
                        break
                if toc_html:
                    break
            except:
                continue
        
        # 如果没找到特定元素，获取整个页面的 HTML
        if not toc_html:
            print("尝试从整个页面提取链接...")
            page_html = driver.page_source
            toc_html = page_html
        
        # 解析 HTML 提取国家
        countries = parse_countries_from_html(toc_html, url)
        
        # 保存页面 HTML 用于调试
        with open('debug_page.html', 'w', encoding='utf-8') as f:
            f.write(driver.page_source)
        print("页面 HTML 已保存到 debug_page.html")
        
        driver.quit()
        
    except Exception as e:
        print(f"Selenium 获取失败: {e}")
        import traceback
        traceback.print_exc()
    
    return countries

def parse_countries_from_html(html: str, base_url: str):
    """从 HTML 中解析国家列表"""
    countries = []
    soup = BeautifulSoup(html, 'html.parser')
    
    # 查找所有链接
    links = soup.find_all('a', href=True)
    
    in_plonkit_section = False
    seen_countries = set()
    
    for link in links:
        href = link.get('href', '')
        text = link.get_text(strip=True)
        
        # 检查是否进入 plonkit 部分
        if 'plonkit' in href.lower() or 'plonkit' in text.lower():
            if any(keyword in text for keyword in ['Plonk It', 'plonkit', '目录']):
                in_plonkit_section = True
                continue
        
        # 如果在 plonkit 部分，且链接看起来像国家页面
        if in_plonkit_section:
            # 排除文件夹/分类
            if any(keyword in text.lower() for keyword in ['亚洲', '非洲', '欧洲', '美洲', '大洋洲', 'asia', 'africa', 'europe', 'america', 'oceania', '目录', 'folder']):
                continue
            
            # 提取国家名
            if href.startswith('http') or href.startswith('/'):
                # 从 URL 提取
                if 'yuque.com' in href or href.startswith('/'):
                    url_parts = href.rstrip('/').split('/')
                    if len(url_parts) > 0:
                        country_slug = url_parts[-1]
                        
                        # 跳过明显不是国家的
                        if country_slug and country_slug not in ['plonkit', 'botswana', 'tuxun', 'chaofun']:
                            if country_slug not in seen_countries:
                                seen_countries.add(country_slug)
                                
                                # 构建完整 URL
                                if href.startswith('/'):
                                    full_url = f"https://www.yuque.com{href}"
                                elif href.startswith('http'):
                                    full_url = href
                                else:
                                    full_url = f"{base_url.rsplit('/', 1)[0]}/{country_slug}"
                                
                                countries.append({
                                    'name': country_slug,
                                    'url': full_url,
                                    'title': text if text else country_slug
                                })
                                print(f"找到国家: {country_slug} - {text}")
    
    # 也尝试从页面文本中提取
    # 查找包含国家名的文本
    all_text = soup.get_text()
    
    # 查找类似 "botswana", "egypt" 等国家名
    country_patterns = [
        r'/([a-z]+)\s*[\u4e00-\u9fff]*',  # URL 中的国家名
        r'(\b[a-z]{4,15}\b)',  # 可能的英文国家名
    ]
    
    # 从链接的 href 中提取所有可能的国家名
    for link in links:
        href = link.get('href', '')
        if '/chaofun/tuxun/' in href:
            match = re.search(r'/chaofun/tuxun/([a-z]+)', href)
            if match:
                country_name = match.group(1)
                if country_name not in ['plonkit', 'botswana', 'tuxun', 'chaofun'] and country_name not in seen_countries:
                    seen_countries.add(country_name)
                    
                    # 检查是否是完整 URL
                    if href.startswith('http'):
                        full_url = href
                    elif href.startswith('/'):
                        full_url = f"https://www.yuque.com{href}"
                    else:
                        full_url = f"https://www.yuque.com/chaofun/tuxun/{country_name}"
                    
                    countries.append({
                        'name': country_name,
                        'url': full_url,
                        'title': link.get_text(strip=True) or country_name
                    })
    
    return countries

def main():
    url = "https://www.yuque.com/chaofun/tuxun/botswana"
    
    print("=" * 60)
    print("从 Yuque 页面提取 Plonk It 目录下的所有国家")
    print("=" * 60)
    
    countries = get_countries_with_selenium(url)
    
    # 去重
    seen = set()
    unique_countries = []
    for country in countries:
        name = country['name'].lower()
        if name not in seen:
            seen.add(name)
            unique_countries.append(country)
    
    if not unique_countries:
        print("\n未找到国家列表")
        print("请检查 debug_page.html 文件，或手动创建国家列表")
        return
    
    print(f"\n找到 {len(unique_countries)} 个国家:")
    for i, country in enumerate(unique_countries, 1):
        print(f"  {i}. {country['name']} - {country.get('title', '')} - {country['url']}")
    
    # 保存到文件
    output_file = 'plonkit_countries_list.json'
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(unique_countries, f, ensure_ascii=False, indent=2)
    
    print(f"\n国家列表已保存到: {output_file}")
    print("\n接下来运行:")
    print(f"  python batch_process_plonkit.py --countries-file {output_file}")

if __name__ == '__main__':
    main()

