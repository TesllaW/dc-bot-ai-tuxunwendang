"""获取 Plonk It 目录下的所有国家列表"""
import requests
from bs4 import BeautifulSoup
import re
import json
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import time
import sys
import io

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def get_countries_from_html(url: str):
    """从HTML中提取目录结构"""
    print(f"获取页面: {url}")
    
    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    })
    
    response = session.get(url, timeout=30)
    response.raise_for_status()
    
    soup = BeautifulSoup(response.text, 'html.parser')
    
    # 查找目录相关的内容
    # Yuque 的目录通常在侧边栏或者某个导航区域
    countries = []
    
    # 方法1: 从 __PRELOADED_DATA__ 中提取
    preload_script = soup.find('script', id='__PRELOADED_DATA__')
    if preload_script and preload_script.string:
        try:
            data = json.loads(preload_script.string)
            # 尝试找到文档树结构
            if 'data' in data:
                tree = data.get('data', {}).get('book', {}).get('toc', {})
                if tree:
                    countries = extract_countries_from_toc(tree, 'plonkit')
        except Exception as e:
            print(f"从 JSON 提取目录失败: {e}")
    
    # 方法2: 使用 Selenium 获取完整页面
    if not countries:
        print("使用 Selenium 获取完整页面...")
        countries = get_countries_with_selenium(url)
    
    return countries

def extract_countries_from_toc(toc_node, target_folder='plonkit'):
    """从目录树中提取 plonkit 文件夹下的国家"""
    countries = []
    
    def traverse(node, in_plonkit=False):
        if isinstance(node, dict):
            title = node.get('title', '').lower()
            url_slug = node.get('url', '') or node.get('slug', '')
            
            # 检查是否进入 plonkit 目录
            if 'plonkit' in title.lower() or 'plonkit' in url_slug.lower():
                in_plonkit = True
            
            # 如果在 plonkit 目录下，且不是文件夹
            if in_plonkit:
                if not node.get('children') or len(node.get('children', [])) == 0:
                    # 这是一个文档，提取国家名
                    country = extract_country_from_title(title, url_slug)
                    if country:
                        countries.append({
                            'name': country,
                            'url': node.get('url', '') or f"https://www.yuque.com/chaofun/tuxun/{url_slug}",
                            'title': node.get('title', '')
                        })
            
            # 递归处理子节点
            children = node.get('children', []) or node.get('items', [])
            for child in children:
                traverse(child, in_plonkit)
        
        elif isinstance(node, list):
            for item in node:
                traverse(item, in_plonkit)
    
    traverse(toc_node)
    return countries

def extract_country_from_title(title, url_slug):
    """从标题或URL中提取国家名"""
    # 从 URL slug 提取
    if url_slug:
        slug_parts = url_slug.split('/')
        if slug_parts:
            last_part = slug_parts[-1]
            # 跳过常见的非国家名称
            if last_part not in ['plonkit', 'botswana', 'asia', 'africa', 'europe', 'america', 'oceania']:
                return last_part
    
    # 从标题提取
    title_lower = title.lower()
    # 移除常见前缀
    for prefix in ['plonkit', '亚洲', '非洲', '欧洲', '美洲', '大洋洲']:
        if prefix in title_lower:
            title_lower = title_lower.replace(prefix, '').strip()
    
    if title_lower and len(title_lower) > 1:
        return title_lower.strip()
    
    return None

def get_countries_with_selenium(url: str):
    """使用 Selenium 获取目录"""
    countries = []
    
    chrome_options = Options()
    chrome_options.add_argument('--headless')
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-gpu')
    chrome_options.add_argument('--lang=zh-CN')
    
    try:
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        
        print(f"访问: {url}")
        driver.get(url)
        
        # 等待页面加载
        time.sleep(5)
        
        # 尝试查找目录/侧边栏
        # Yuque 的目录可能在 .ne-sidebar, .toc, 或其他元素中
        selectors = [
            '.ne-sidebar',
            '.sidebar',
            '[class*="toc"]',
            '[class*="catalog"]',
            '[class*="menu"]'
        ]
        
        toc_found = False
        for selector in selectors:
            try:
                toc_element = driver.find_element(By.CSS_SELECTOR, selector)
                if toc_element:
                    html = toc_element.get_attribute('innerHTML')
                    countries = parse_countries_from_html(html)
                    if countries:
                        toc_found = True
                        break
            except:
                continue
        
        # 如果没找到，尝试从页面链接中提取
        if not toc_found:
            links = driver.find_elements(By.TAG_NAME, 'a')
            for link in links:
                href = link.get_attribute('href') or ''
                text = link.text.strip()
                
                # 查找包含 plonkit 的链接
                if 'plonkit' in href.lower() or 'plonkit' in text.lower():
                    country = extract_country_from_title(text, href)
                    if country and country not in ['plonkit', 'asia', 'africa', 'europe']:
                        countries.append({
                            'name': country,
                            'url': href,
                            'title': text
                        })
        
        driver.quit()
        
    except Exception as e:
        print(f"Selenium 获取失败: {e}")
        # 返回手动配置的国家列表作为后备
        return get_manual_country_list()
    
    # 去重
    seen = set()
    unique_countries = []
    for country in countries:
        name = country['name'].lower()
        if name not in seen and name:
            seen.add(name)
            unique_countries.append(country)
    
    return unique_countries

def parse_countries_from_html(html: str):
    """从HTML中解析国家列表"""
    countries = []
    soup = BeautifulSoup(html, 'html.parser')
    
    links = soup.find_all('a')
    for link in links:
        href = link.get('href', '')
        text = link.get_text(strip=True)
        
        if 'plonkit' in href.lower():
            country = extract_country_from_title(text, href)
            if country:
                countries.append({
                    'name': country,
                    'url': href if href.startswith('http') else f"https://www.yuque.com{href}",
                    'title': text
                })
    
    return countries

def get_manual_country_list():
    """手动配置的常见国家列表（作为后备）"""
    # 这是常见的一些国家，但最好还是从页面获取
    return []

def main():
    url = "https://www.yuque.com/chaofun/tuxun/botswana"
    
    print("=" * 60)
    print("获取 Plonk It 目录下的国家列表")
    print("=" * 60)
    
    countries = get_countries_from_html(url)
    
    if not countries:
        print("\n未找到国家列表，可能需要手动配置")
        print("请提供国家列表或者检查页面结构")
        return
    
    print(f"\n找到 {len(countries)} 个国家:")
    for i, country in enumerate(countries, 1):
        print(f"  {i}. {country['name']} - {country.get('title', '')}")
    
    # 保存到文件
    output_file = 'plonkit_countries.json'
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(countries, f, ensure_ascii=False, indent=2)
    
    print(f"\n国家列表已保存到: {output_file}")
    print("\n接下来可以使用 batch_yuque_scraper.py 批量处理这些国家")

if __name__ == '__main__':
    main()

