"""语雀数据抓取脚本"""
import json
import time
import argparse
import requests
import sys
import io
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional
from bs4 import BeautifulSoup
import re

# 设置输出编码为 UTF-8（Windows 兼容）
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')


class YuqueScraper:
    def __init__(self, rate_limit: float = 1.0, max_retries: int = 3):
        self.rate_limit = rate_limit
        self.max_retries = max_retries
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8'
        })
        self.last_request_time = 0
    
    def _rate_limit_wait(self):
        """速率限制：≤1 请求/秒"""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.rate_limit:
            time.sleep(self.rate_limit - elapsed)
        self.last_request_time = time.time()
    
    def fetch_page(self, url: str) -> str:
        """抓取页面，失败重试 3 次"""
        for attempt in range(self.max_retries):
            try:
                self._rate_limit_wait()
                response = self.session.get(url, timeout=30)
                response.raise_for_status()
                response.encoding = 'utf-8'
                return response.text
            except Exception as e:
                if attempt < self.max_retries - 1:
                    print(f"  重试 {attempt + 1}/{self.max_retries}: {url}")
                    time.sleep(2 ** attempt)  # 指数退避
                else:
                    raise Exception(f"抓取失败 {url}: {e}")
    
    def _extract_from_html_structure(self, soup: BeautifulSoup, url: str) -> List[Dict]:
        """从HTML结构中提取内容（识别步骤和模块）"""
        sections = []
        
        # 查找主要内容区域
        viewer_body = soup.select_one('.ne-viewer-body')
        if not viewer_body:
            return sections
        
        # 提取所有子元素（保留顺序）
        elements = []
        for child in viewer_body.children:
            if hasattr(child, 'name'):
                elements.append(child)
        
        if not elements:
            return sections
        
        # 识别步骤和模块
        current_step = None
        current_module_index = 0
        current_module_texts = []
        
        i = 0
        while i < len(elements):
            elem = elements[i]
            tag_name = elem.name if hasattr(elem, 'name') else ''
            
            # 检查是否是步骤标题 (ne-h1, fontsize=22, 包含"第X步")
            if tag_name == 'ne-h1':
                text = elem.get_text(strip=True)
                step_match = re.match(r'^(第[一二三四五六七八九十\d]+步)[\s\-—–]+(.+)', text)
                if step_match:
                    # 保存之前的模块内容
                    if current_module_texts:
                        module_text = ' '.join(current_module_texts).strip()
                        if module_text and len(module_text) > 10:
                            if not re.match(r'^[A-Z0-9\s]+$', module_text):
                                sections.append({
                                    'section_path': [current_step, f'模块{current_module_index}'] if current_step else [],
                                    'text': module_text
                                })
                        current_module_texts = []
                    
                    current_step = step_match.group(1) + ' - ' + step_match.group(2).strip()
                    current_module_index = 0
                    i += 1
                    continue
            
            # 检查是否是图片容器（图片是模块的分隔符）
            is_image = False
            if tag_name == 'img':
                is_image = True
            elif hasattr(elem, 'get'):
                classes = elem.get('class', [])
                if classes and any('image' in str(c).lower() and 'wrap' in str(c).lower() for c in classes):
                    is_image = True
                elif elem.find('img'):
                    is_image = True
            
            if is_image:
                # 图片之前的所有文本构成一个模块
                if current_module_texts:
                    module_text = ' '.join(current_module_texts).strip()
                    if module_text and len(module_text) > 10:
                        if not re.match(r'^[A-Z0-9\s]+$', module_text):
                            current_module_index += 1
                            sections.append({
                                'section_path': [current_step, f'模块{current_module_index}'] if current_step else [],
                                'text': module_text
                            })
                    current_module_texts = []
                i += 1
                continue
            
            # 提取文本内容
            if hasattr(elem, 'get_text'):
                text = elem.get_text(strip=True)
                if text and len(text.strip()) > 3:
                    if not re.match(r'^image.*\.png', text, re.I):
                        if not re.match(r'^第[一二三四五六七八九十\d]+步', text):
                            if not re.match(r'^[A-Z0-9\s\-]+$', text) or len(text) > 20:
                                # 检查是否是练习地图说明（「AI生成」开头）- 需要查找图片链接
                                if text.strip().startswith('「AI生成') or ('AI生成' in text and 'Botswana' in text):
                                    # 查找附近的图片链接
                                    image_url = None
                                    for offset in [-1, 1, -2, 2]:
                                        j = i + offset
                                        if 0 <= j < len(elements):
                                            check_elem = elements[j]
                                            if hasattr(check_elem, 'name') and check_elem.name == 'img':
                                                image_url = check_elem.get('src', '') or check_elem.get('data-src', '')
                                                break
                                            elif check_elem.find('img'):
                                                img = check_elem.find('img')
                                                image_url = img.get('src', '') or img.get('data-src', '')
                                                break
                                    
                                    # 保存之前的模块
                                    if current_module_texts:
                                        module_text = ' '.join(current_module_texts).strip()
                                        if module_text and len(module_text) > 10 and not re.match(r'^[A-Z0-9\s]+$', module_text):
                                            current_module_index += 1
                                            sections.append({
                                                'section_path': [current_step, f'模块{current_module_index}'] if current_step else [],
                                                'text': module_text
                                            })
                                        current_module_texts = []
                                    
                                    # 保存练习地图（带图片链接）
                                    map_text = text.strip()
                                    if image_url:
                                        map_text = f"{text.strip()} [图片链接: {image_url}]"
                                    current_module_index += 1
                                    sections.append({
                                        'section_path': [current_step, f'模块{current_module_index}'] if current_step else [],
                                        'text': map_text
                                    })
                                    continue
                                
                                # 检查是否是版权信息（「译对」开头）- 单独模块
                                if '译对' in text and 'Plonk' in text:
                                    # 保存之前的模块
                                    if current_module_texts:
                                        module_text = ' '.join(current_module_texts).strip()
                                        if module_text and len(module_text) > 10 and not re.match(r'^[A-Z0-9\s]+$', module_text):
                                            current_module_index += 1
                                            sections.append({
                                                'section_path': [current_step, f'模块{current_module_index}'] if current_step else [],
                                                'text': module_text
                                            })
                                        current_module_texts = []
                                    
                                    # 版权信息单独模块
                                    current_module_index += 1
                                    sections.append({
                                        'section_path': [current_step, f'模块{current_module_index}'] if current_step else [],
                                        'text': text.strip()
                                    })
                                    continue
                                
                                current_module_texts.append(text.strip())
            
            i += 1
        
        # 保存最后一个模块
        if current_module_texts:
            module_text = ' '.join(current_module_texts).strip()
            if module_text and len(module_text) > 10:
                if not re.match(r'^[A-Z0-9\s]+$', module_text):
                    sections.append({
                        'section_path': [current_step, f'模块{current_module_index + 1}'] if current_step else [],
                        'text': module_text
                    })
        
        return sections
    
    def _extract_from_text(self, content_text: str) -> List[Dict]:
        """从纯文本中提取（回退方案）"""
        sections = []
        paragraphs = [p.strip() for p in content_text.split('\n') if p.strip() and len(p.strip()) > 5]
        
        current_step = None
        current_module_index = 0
        current_text = []
        
        for para in paragraphs:
            if any(kw in para for kw in ['登录', '注册', '©', 'Copyright', 'Cookie', '隐私', '使用条款']):
                continue
            
            step_match = re.match(r'^(第[一二三四五六七八九十\d]+步)[\s\-—–]+(.+)', para)
            if step_match:
                if current_text:
                    sections.append({
                        'section_path': [current_step, f'模块{current_module_index + 1}'] if current_step and current_module_index > 0 else [current_step] if current_step else [],
                        'text': ' '.join(current_text).strip()
                    })
                    current_text = []
                current_step = step_match.group(1) + ' - ' + step_match.group(2).strip()
                current_module_index = 0
                continue
            
            # 检查是否是练习地图说明（需要分离）
            if 'AI生成' in para and 'Botswana' in para:
                # 保存之前的模块
                if current_text:
                    current_module_index += 1
                    sections.append({
                        'section_path': [current_step, f'模块{current_module_index}'] if current_step else [],
                        'text': ' '.join(current_text).strip()
                    })
                    current_text = []
                
                # 练习地图单独一个模块
                current_module_index += 1
                sections.append({
                    'section_path': [current_step, f'模块{current_module_index}'] if current_step else [],
                    'text': para
                })
                continue
            
            # 检查是否是版权信息（需要分离）
            if '译对' in para and ('Plonk' in para or 'notarya' in para):
                # 保存之前的模块
                if current_text:
                    current_module_index += 1
                    sections.append({
                        'section_path': [current_step, f'模块{current_module_index}'] if current_step else [],
                        'text': ' '.join(current_text).strip()
                    })
                    current_text = []
                
                # 版权信息单独一个模块
                current_module_index += 1
                sections.append({
                    'section_path': [current_step, f'模块{current_module_index}'] if current_step else [],
                    'text': para
                })
                continue
            
            chinese_count = len(re.findall(r'[\u4e00-\u9fff]', para))
            english_words = len(re.findall(r'\b[a-zA-Z]+\b', para))
            if (chinese_count > 3 or english_words > 2):
                current_text.append(para)
        
        if current_text:
            current_module_index += 1
            sections.append({
                'section_path': [current_step, f'模块{current_module_index}'] if current_step and current_module_index > 0 else [current_step] if current_step else [],
                'text': ' '.join(current_text).strip()
            })
        
        return sections
    
    def extract_content_from_yuque(self, html: str, url: str) -> List[Dict]:
        """从语雀页面提取内容"""
        soup = BeautifulSoup(html, 'html.parser')
        sections = []
        
        # 方法1: 尝试查找语雀特定的内容区域
        # 语雀通常使用特定的 class 名称
        yuque_selectors = [
            {'class': lambda x: x and ('editor' in x.lower() or 'content' in x.lower())},
            {'id': lambda x: x and 'editor' in x.lower()},
            {'class': lambda x: x and 'ne-viewer' in x.lower()},  # 语雀编辑器视图
        ]
        
        main_content = None
        for selector in yuque_selectors:
            result = soup.find('div', selector)
            if result:
                text = result.get_text(strip=True)
                if len(text) > 100:  # 确保有足够内容
                    main_content = result
                    break
        
        # 方法2: 尝试从 script 标签中提取数据（语雀可能使用服务端渲染）
        if not main_content:
            # 查找所有script标签
            scripts = soup.find_all('script')
            print(f"  检查 {len(scripts)} 个script标签...")
            
            for script in scripts:
                script_text = script.string
                if not script_text:
                    continue
                
                # 查找可能的JSON数据
                json_patterns = [
                    (r'window\.__INITIAL_STATE__\s*=\s*({.*?});', re.DOTALL),
                    (r'window\.appData\s*=\s*({.*?});', re.DOTALL),
                    (r'\{[^{}]*"content"[^{}]*"[^"]+"[^{}]*\}', re.DOTALL),
                    (r'\{[^{}]*"body"[^{}]*"[^"]+"[^{}]*\}', re.DOTALL),
                ]
                
                for pattern, flags in json_patterns:
                    matches = re.findall(pattern, script_text, flags)
                    if matches:
                        print(f"  在script中找到JSON数据模式...")
                        try:
                            for match in matches[:3]:  # 只处理前3个匹配
                                if isinstance(match, tuple):
                                    match = match[0]
                                if match.startswith('{'):
                                    try:
                                        data = json.loads(match)
                                        # 递归查找文本内容
                                        content = self._extract_text_from_json(data)
                                        if content:
                                            sections.append({
                                                'section_path': [],
                                                'text': content
                                            })
                                    except json.JSONDecodeError:
                                        # 尝试提取未转义的文本内容
                                        content_match = re.search(r'"content"\s*:\s*"([^"]+)"', match)
                                        if not content_match:
                                            content_match = re.search(r'"body"\s*:\s*"([^"]+)"', match)
                                        if content_match:
                                            content = content_match.group(1)
                                            # 尝试解码HTML实体
                                            from html import unescape
                                            content = unescape(content)
                                            if len(content) > 50:
                                                sections.append({
                                                    'section_path': [],
                                                    'text': content
                                                })
                        except Exception as e:
                            print(f"    解析JSON失败: {e}")
                
                # 尝试直接查找HTML内容（语雀可能将内容编码在script中）
                if 'content' in script_text.lower() or 'body' in script_text.lower():
                    # 查找可能包含HTML的内容
                    html_content_match = re.search(r'<[^>]+>.*?</[^>]+>', script_text, re.DOTALL)
                    if html_content_match:
                        html_snippet = html_content_match.group(0)
                        html_soup = BeautifulSoup(html_snippet, 'html.parser')
                        text = html_soup.get_text(strip=True)
                        if len(text) > 100:
                            sections.append({
                                'section_path': [],
                                'text': text
                            })
        
        # 方法3: 查找所有包含大量文本的 div
        if not main_content:
            all_divs = soup.find_all('div')
            for div in all_divs:
                text = div.get_text(strip=True)
                # 检查是否包含中文（语雀文档通常是中文）
                chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
                if len(text) > 200 and chinese_chars > 10:  # 至少200字符且包含中文
                    # 检查是否包含导航或无关内容
                    if not any(kw in text.lower() for kw in ['登录', '注册', '首页', '帮助']):
                        main_content = div
                        break
        
        if main_content:
            # 移除无关元素
            for tag in main_content.find_all(['script', 'style', 'nav', 'header', 'footer', 'button']):
                tag.decompose()
            
            # 提取所有段落和标题
            current_section_path = []
            seen_texts = set()  # 去重
            
            # 按层级提取内容
            for elem in main_content.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'div', 'li', 'span']):
                tag_name = elem.name
                text = elem.get_text(strip=True)
                
                if not text or len(text) < 10:
                    continue
                
                # 去重
                text_hash = hash(text[:50])
                if text_hash in seen_texts:
                    continue
                seen_texts.add(text_hash)
                
                # 如果是标题，更新路径
                if tag_name.startswith('h'):
                    level = int(tag_name[1])
                    current_section_path = current_section_path[:level-1]
                    current_section_path.append(text)
                # 如果是段落或其他内容
                elif tag_name in ['p', 'div', 'li', 'span']:
                    # 检查是否是纯文本内容
                    if len(text) > 20 and not any(kw in text for kw in ['登录', '注册', '©', 'Copyright']):
                        sections.append({
                            'section_path': current_section_path.copy() if current_section_path else [],
                            'text': text
                        })
        
        # 方法4: 尝试使用 Selenium（如果可用）来获取动态内容
        if not sections:
            try:
                from selenium import webdriver
                from selenium.webdriver.chrome.options import Options
                from selenium.webdriver.common.by import By
                from selenium.webdriver.support.ui import WebDriverWait
                from selenium.webdriver.support import expected_conditions as EC
                
                print("  尝试使用 Selenium 获取动态内容...")
                chrome_options = Options()
                chrome_options.add_argument('--headless')
                chrome_options.add_argument('--no-sandbox')
                chrome_options.add_argument('--disable-dev-shm-usage')
                chrome_options.add_argument('--disable-gpu')
                
                # 尝试多种方式初始化Chrome驱动
                driver = None
                try:
                    driver = webdriver.Chrome(options=chrome_options)
                except Exception as e1:
                    try:
                        # 尝试使用webdriver-manager自动管理驱动
                        from selenium.webdriver.chrome.service import Service
                        try:
                            from webdriver_manager.chrome import ChromeDriverManager
                            service = Service(ChromeDriverManager().install())
                            driver = webdriver.Chrome(service=service, options=chrome_options)
                        except ImportError:
                            print("    提示: 安装 webdriver-manager 可以自动管理驱动: pip install webdriver-manager")
                            raise e1
                    except Exception as e2:
                        print(f"    无法初始化Chrome驱动: {e2}")
                        raise
                
                try:
                    driver.get(url)
                    # 等待内容加载
                    time.sleep(5)  # 增加等待时间确保内容完全加载
                    
                    # 尝试查找主要内容
                    content_text = None
                    try:
                        # 方法1: 查找article标签
                        content_elem = WebDriverWait(driver, 10).until(
                            EC.presence_of_element_located((By.TAG_NAME, "article"))
                        )
                        content_text = content_elem.text
                    except:
                        try:
                            # 方法2: 查找包含大量文本的div
                            all_divs = driver.find_elements(By.TAG_NAME, "div")
                            for div in all_divs:
                                text = div.text.strip()
                                chinese_count = len(re.findall(r'[\u4e00-\u9fff]', text))
                                if len(text) > 500 and chinese_count > 20:
                                    content_text = text
                                    break
                        except:
                            pass
                    
                    # 方法3: 尝试查找更具体的内容区域
                    if not content_text:
                        try:
                            # 查找可能的编辑器内容区域
                            content_selectors = [
                                (By.CLASS_NAME, "ne-viewer"),
                                (By.CLASS_NAME, "editor-content"),
                                (By.CLASS_NAME, "yuque-doc-content"),
                                (By.ID, "editor"),
                            ]
                            for selector_type, selector_value in content_selectors:
                                try:
                                    elem = driver.find_element(selector_type, selector_value)
                                    if elem.text and len(elem.text) > 200:
                                        content_text = elem.text
                                        break
                                except:
                                    continue
                        except:
                            pass
                    
                    # 方法4: 如果还没找到，使用body文本
                    if not content_text:
                        body_elem = driver.find_element(By.TAG_NAME, "body")
                        # 尝试获取带结构的文本（保留更多格式信息）
                        try:
                            # 尝试查找文档内容容器
                            doc_elem = driver.find_element(By.CSS_SELECTOR, ".ne-viewer-body, .yuque-doc-content, article")
                            content_text = doc_elem.text
                        except:
                            content_text = body_elem.text
                finally:
                    driver.quit()
                
                # 使用HTML解析方式提取（更准确）
                # 将HTML文本转换为BeautifulSoup对象重新解析
                html_soup = BeautifulSoup(html, 'html.parser')
                sections = self._extract_from_html_structure(html_soup, url)
                
                if not sections:
                    # 如果HTML解析失败，回退到文本解析
                    print("   HTML结构解析未找到内容，使用文本解析...")
                    sections = self._extract_from_text(content_text)
                
                if sections:
                    print(f"  使用 Selenium 提取到 {len(sections)} 个段落")
                    
            except ImportError:
                print("  Selenium 未安装，跳过动态内容提取")
                print("  提示: 如果页面是动态加载的，请安装 selenium: pip install selenium")
            except Exception as e:
                print(f"  Selenium 提取失败: {e}")
        
        # 方法5: 如果仍然没有内容，使用全文提取
        if not sections:
            print("  使用全文提取方式...")
            # 移除脚本和样式
            for tag in soup(["script", "style", "nav", "header", "footer", "button", "input"]):
                tag.decompose()
            
            # 获取所有文本
            all_text = soup.get_text(separator='\n', strip=True)
            # 按段落分割
            paragraphs = [p.strip() for p in all_text.split('\n') if p.strip() and len(p.strip()) > 30]
            
            # 过滤明显无关的内容
            filtered_paragraphs = []
            for para in paragraphs:
                # 检查是否包含有意义的内容（包含中文或英文单词）
                chinese_count = len(re.findall(r'[\u4e00-\u9fff]', para))
                english_words = len(re.findall(r'\b[a-zA-Z]+\b', para))
                # 排除明显的导航或无关内容
                if (chinese_count > 5 or english_words > 3) and not any(kw in para for kw in 
                    ['登录', '注册', '©', 'Copyright', 'Cookie', '隐私', '使用条款']):
                    filtered_paragraphs.append(para)
            
            for para in filtered_paragraphs:
                sections.append({
                    'section_path': [],
                    'text': para
                })
        
        return sections
    
    def _extract_text_from_json(self, data, max_depth=3, current_depth=0):
        """递归从JSON中提取文本内容"""
        if current_depth >= max_depth:
            return None
        
        if isinstance(data, dict):
            # 优先查找 content, body, text 等字段
            for key in ['content', 'body', 'text', 'description', 'title']:
                if key in data:
                    value = data[key]
                    if isinstance(value, str) and len(value) > 50:
                        return value
            # 递归查找
            for value in data.values():
                result = self._extract_text_from_json(value, max_depth, current_depth + 1)
                if result:
                    return result
        elif isinstance(data, list):
            for item in data:
                result = self._extract_text_from_json(item, max_depth, current_depth + 1)
                if result:
                    return result
        elif isinstance(data, str) and len(data) > 50:
            return data
        
        return None
    
    def scrape_yuque_page(self, url: str, country: str) -> List[dict]:
        """抓取语雀页面"""
        print(f"抓取语雀页面: {url}")
        
        html = self.fetch_page(url)
        print(f"  HTML 长度: {len(html)} 字符")
        
        # 优先使用HTML结构提取（识别步骤和模块）
        soup = BeautifulSoup(html, 'html.parser')
        sections = self._extract_from_html_structure(soup, url)
        
        # 如果HTML结构提取失败，回退到其他方法
        if not sections:
            print("  HTML结构提取未找到内容，尝试其他方法...")
            sections = self.extract_content_from_yuque(html, url)
        
        print(f"  提取到 {len(sections)} 个原始段落")
        
        if not sections:
            print("  警告: 未提取到任何内容，可能需要调整提取逻辑")
            return []
        
        # 生成记录
        records = []
        for i, section in enumerate(sections):
            # 生成 ID
            section_path_str = ' > '.join(section['section_path']) if section['section_path'] else '正文'
            chunk_id = f"yuque_{country}_{i}_{hash(section['text'][:50]) % 100000}"
            
            record = {
                'id': chunk_id,
                'url': url,
                'country': country,
                'section_path': section['section_path'],
                'text': section['text'],
                'char_count': len(section['text']),
                'captured_at': datetime.now().isoformat(),
                'source': 'yuque'
            }
            records.append(record)
        
        print(f"  最终生成 {len(records)} 个片段")
        return records
    
    def save_records(self, records: List[dict], output_path: Path):
        """保存为 JSONL 格式"""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            for record in records:
                f.write(json.dumps(record, ensure_ascii=False) + '\n')
        print(f"保存到: {output_path}")


def main():
    parser = argparse.ArgumentParser(description='抓取语雀页面数据')
    parser.add_argument(
        '--url',
        required=True,
        help='语雀页面 URL'
    )
    parser.add_argument(
        '--country',
        required=True,
        help='国家名称（用于标识）'
    )
    parser.add_argument(
        '--output-dir',
        default='data/raw',
        help='输出目录'
    )
    
    args = parser.parse_args()
    output_dir = Path(args.output_dir)
    country = args.country.lower().replace(' ', '-')
    
    scraper = YuqueScraper()
    
    try:
        print(f"\n开始抓取: {args.country}")
        records = scraper.scrape_yuque_page(args.url, country)
        
        if records:
            output_path = output_dir / f"{country}.jsonl"
            scraper.save_records(records, output_path)
            print(f"\n[成功] 保存了 {len(records)} 个片段到 {output_path}")
        else:
            print(f"\n[警告] 未提取到内容")
    except Exception as e:
        print(f"\n[失败] {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()

