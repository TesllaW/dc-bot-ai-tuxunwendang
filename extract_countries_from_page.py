"""从 Yuque 页面提取所有国家链接"""
import requests
from bs4 import BeautifulSoup
import json
import re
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

# 需要排除的省份/地区名（中文拼音）
EXCLUDED_NAMES = {
    'hebei', 'beijing', 'shanghai', 'tianjin', 'chongqing',
    'guangdong', 'jiangsu', 'zhejiang', 'shandong', 'henan',
    'sichuan', 'hubei', 'hunan', 'anhui', 'jiangxi', 'shanxi',
    'liaoning', 'jilin', 'heilongjiang', 'fujian', 'yunnan',
    'guizhou', 'gansu', 'xinjiang', 'guangxi', 'neimenggu',
    'ningxia', 'hainan', 'qinghai', 'xizang', 'taiwan',
    'hongkong', 'macau', 'macao'
}

# 需要包含的特殊地区/岛屿（即使用省份名格式也保留）
INCLUDED_NAMES = {
    'antarctica',  # 南极洲
    'falkland-islands',  # 福克兰群岛
    'falklands',  # 福克兰群岛的另一种写法
}

def is_country_name(name: str) -> bool:
    """判断是否是 country 名称"""
    name_lower = name.lower().strip()
    
    # 排除空值
    if not name_lower:
        return False
    
    # 特殊包含列表
    if name_lower in INCLUDED_NAMES:
        return True
    
    # 排除明显的省份名
    if name_lower in EXCLUDED_NAMES:
        return False
    
    # 排除一些明显不是国家的
    excluded_patterns = [
        r'^plonkit$',
        r'^tuxun$',
        r'^chaofun$',
        r'^botswana$',  # 这是示例，实际会包含
        r'^\d+$',  # 纯数字
        r'^test',
        r'^demo',
    ]
    
    for pattern in excluded_patterns:
        if re.match(pattern, name_lower):
            return False
    
    # 如果包含连字符（如 falkland-islands），更可能是地区/岛屿
    if '-' in name_lower:
        return True
    
    # 如果是岛屿名（通常较短，3-10个字母），也可以包含
    if 3 <= len(name_lower) <= 15:
        return True
    
    return True  # 默认保留，让用户决定

def extract_from_toc_json(toc_node):
    """从目录 JSON 节点中递归提取国家"""
    countries = []
    
    def traverse(node, in_plonkit=False):
        if isinstance(node, dict):
            title = node.get('title', '').lower()
            url = node.get('url', '') or node.get('slug', '')
            
            # 检查是否进入 plonkit
            if 'plonkit' in title or 'plonkit' in str(url).lower():
                in_plonkit = True
            
            # 如果在 plonkit 下，且是文档（不是文件夹）
            if in_plonkit:
                # 从 URL 提取国家名
                if url:
                    match = re.search(r'/chaofun/tuxun/([^/?#\s]+)', str(url))
                    if match:
                        country_slug = match.group(1).lower().strip()
                        if is_country_name(country_slug):
                            full_url = f"https://www.yuque.com/chaofun/tuxun/{country_slug}" if not url.startswith('http') else url
                            countries.append({
                                'name': country_slug,
                                'url': full_url,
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

def extract_countries_from_page(url: str):
    """从页面提取所有国家链接"""
    print(f"访问页面: {url}")
    
    chrome_options = Options()
    chrome_options.add_argument('--headless')
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--lang=zh-CN')
    
    countries = []
    seen = set()
    
    try:
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        
        driver.get(url)
        
        # 等待页面加载
        print("等待页面加载...")
        time.sleep(5)
        
        # 尝试展开目录树和滚动
        try:
            print("尝试展开目录树...")
            
            # 查找所有包含 "plonkit" 或 "Plonk" 的元素
            try:
                plonkit_elements = driver.find_elements(By.XPATH, 
                    "//*[contains(text(), 'plonkit') or contains(text(), 'Plonk') or contains(text(), 'Plonk It')]")
                for elem in plonkit_elements:
                    try:
                        # 查找父级中的折叠按钮
                        collapse_btn = elem.find_element(By.XPATH, 
                            "./ancestor::*//*[contains(@class, 'collapse') or contains(@class, 'icon')]")
                        driver.execute_script("arguments[0].click();", collapse_btn)
                        print("点击了展开按钮")
                        time.sleep(0.5)
                    except:
                        # 直接点击元素本身
                        try:
                            driver.execute_script("arguments[0].click();", elem)
                            print("点击了 plonkit 元素")
                            time.sleep(0.5)
                        except:
                            continue
            except:
                pass
            
            # 查找并点击所有折叠按钮（在侧边栏中）
            try:
                collapse_buttons = driver.find_elements(By.CSS_SELECTOR, 
                    '[class*="collapseIconWrapper"], '
                    '[class*="collapseContent"], '
                    '[class*="collapse"]')
                
                for i, btn in enumerate(collapse_buttons[:20]):  # 点击更多按钮
                    try:
                        driver.execute_script("arguments[0].scrollIntoView(true);", btn)
                        time.sleep(0.2)
                        driver.execute_script("arguments[0].click();", btn)
                        if i < 5:
                            print(f"点击了折叠按钮 {i+1}")
                        time.sleep(0.3)
                    except:
                        continue
            except:
                pass
            
            # 滚动目录区域多次
            for scroll in range(5):
                try:
                    sidebar = driver.find_element(By.CSS_SELECTOR, 
                        '.sidebar, .ne-sidebar, [class*="sidebar"], [class*="catalog"]')
                    current_scroll = driver.execute_script("return arguments[0].scrollTop;", sidebar)
                    driver.execute_script("arguments[0].scrollTop += 500;", sidebar)
                    time.sleep(0.5)
                    
                    # 检查是否已经到底
                    new_scroll = driver.execute_script("return arguments[0].scrollTop;", sidebar)
                    if new_scroll == current_scroll:
                        break
                except:
                    break
            
            time.sleep(3)
            print("目录展开完成")
            
            # 重新获取页面 HTML（展开后）
            page_html = driver.page_source
        except Exception as e:
            print(f"展开目录失败: {e}")
            # 即使失败也获取 HTML
            page_html = driver.page_source
        
        # 如果上面没有获取，这里再获取一次
        if 'page_html' not in locals():
            page_html = driver.page_source
        
        # 保存用于调试
        with open('debug_catalog_page.html', 'w', encoding='utf-8') as f:
            f.write(page_html)
        print("页面 HTML 已保存到 debug_catalog_page.html")
        
        # 使用 BeautifulSoup 解析
        soup = BeautifulSoup(page_html, 'html.parser')
        
        # 先尝试从 __PRELOADED_DATA__ 提取
        countries_from_json = []
        try:
            preload_script = soup.find('script', id='__PRELOADED_DATA__')
            if preload_script and preload_script.string:
                import json as json_lib
                data = json_lib.loads(preload_script.string)
                # 查找文档树结构
                if 'data' in data:
                    book_data = data.get('data', {}).get('book', {})
                    toc = book_data.get('toc', {})
                    if toc:
                        countries_from_json = extract_from_toc_json(toc)
                        print(f"从 JSON 数据中找到 {len(countries_from_json)} 个国家")
        except Exception as e:
            print(f"从 JSON 提取失败: {e}")
        
        # 方法1: 使用 Selenium 直接查找所有链接元素（更可靠）
        try:
            selenium_links = driver.find_elements(By.CSS_SELECTOR, 'a[href*="/chaofun/tuxun/"]')
            print(f"Selenium 找到 {len(selenium_links)} 个链接元素")
            
            for link_elem in selenium_links:
                try:
                    href = link_elem.get_attribute('href')
                    text = link_elem.text.strip()
                    
                    match = re.search(r'/chaofun/tuxun/([^/?#\s]+)', href)
                    if match:
                        country_slug = match.group(1).lower().strip()
                        if is_country_name(country_slug) and country_slug not in seen:
                            seen.add(country_slug)
                            countries.append({
                                'name': country_slug,
                                'url': href if href.startswith('http') else f"https://www.yuque.com/chaofun/tuxun/{country_slug}",
                                'title': text if text else country_slug
                            })
                            print(f"从 Selenium 元素找到: {country_slug} - {text}")
                except Exception as e:
                    print(f"处理链接元素失败: {e}")
        except Exception as e:
            print(f"Selenium 查找链接失败: {e}")
        
        # 方法2: 从 HTML 中的链接提取
        all_links = soup.find_all('a', href=True)
        
        for link in all_links:
            href = link.get('href', '')
            
            # 匹配格式: /chaofun/tuxun/{country_name}
            match = re.search(r'/chaofun/tuxun/([^/?#\s]+)', href)
            if match:
                country_slug = match.group(1).lower().strip()
                link_text = link.get_text(strip=True)
                
                # 检查是否是 country
                if is_country_name(country_slug):
                    # 构建完整 URL
                    if href.startswith('/'):
                        full_url = f"https://www.yuque.com{href}"
                    elif href.startswith('http'):
                        full_url = href
                    else:
                        full_url = f"https://www.yuque.com/chaofun/tuxun/{country_slug}"
                    
                    # 去重
                    if country_slug not in seen:
                        seen.add(country_slug)
                        countries.append({
                            'name': country_slug,
                            'url': full_url,
                            'title': link_text if link_text else country_slug
                        })
                        print(f"从链接找到: {country_slug} - {link_text}")
        
        # 方法2: 从页面文本中直接查找所有可能的 URL
        page_text = soup.get_text()
        url_pattern = re.compile(r'https?://www\.yuque\.com/chaofun/tuxun/([a-z-]+)', re.IGNORECASE)
        for match in url_pattern.finditer(page_text):
            country_slug = match.group(1).lower().strip()
            if is_country_name(country_slug) and country_slug not in seen:
                seen.add(country_slug)
                full_url = f"https://www.yuque.com/chaofun/tuxun/{country_slug}"
                countries.append({
                    'name': country_slug,
                    'url': full_url,
                    'title': country_slug
                })
                print(f"从文本找到: {country_slug}")
        
        # 合并从 JSON 和 HTML 提取的国家
        all_countries_dict = {}
        for c in countries:
            all_countries_dict[c['name']] = c
        for c in countries_from_json:
            if c['name'] not in all_countries_dict:
                all_countries_dict[c['name']] = c
                print(f"从 JSON 找到: {c['name']} - {c.get('title', '')}")
        
        countries = list(all_countries_dict.values())
        
        driver.quit()
        
    except Exception as e:
        print(f"提取失败: {e}")
        import traceback
        traceback.print_exc()
    
    return countries

def main():
    url = "https://www.yuque.com/chaofun/tuxun/botswana"
    
    print("=" * 60)
    print("从 Yuque 页面提取所有国家链接")
    print("=" * 60)
    print()
    
    countries = extract_countries_from_page(url)
    
    # 排序
    countries.sort(key=lambda x: x['name'])
    
    print(f"\n找到 {len(countries)} 个国家/地区:")
    for i, country in enumerate(countries, 1):
        print(f"  {i}. {country['name']} - {country.get('title', '')}")
    
    if not countries:
        print("\n未找到任何国家，请检查:")
        print("  1. 页面是否正确加载（查看 debug_catalog_page.html）")
        print("  2. 目录结构是否包含 /chaofun/tuxun/ 链接")
        return
    
    # 保存到文件
    output_file = 'plonkit_countries_complete.json'
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(countries, f, ensure_ascii=False, indent=2)
    
    print(f"\n国家列表已保存到: {output_file}")
    print("\n接下来运行批量处理:")
    print(f"  python batch_process_plonkit.py --countries-file {output_file}")

if __name__ == '__main__':
    main()

