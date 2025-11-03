"""工具函数模块"""
import re
import json
import hashlib
from datetime import datetime
from typing import List, Dict, Any
from urllib.parse import urlparse
from bs4 import BeautifulSoup, Tag, NavigableString


def generate_id(url: str, section_path: List[str], text: str) -> str:
    """生成全局唯一 ID"""
    content = f"{url}:{':'.join(section_path)}:{text[:100]}"
    return hashlib.sha256(content.encode('utf-8')).hexdigest()[:16]


def clean_text(text: str) -> str:
    """清洗文本：统一空白，去重"""
    # 统一空白字符
    text = re.sub(r'\s+', ' ', text)
    # 去除首尾空白
    text = text.strip()
    return text


def extract_preloaded_data(html: str) -> dict:
    """提取 __PRELOADED_DATA__ 中的JSON数据"""
    soup = BeautifulSoup(html, 'lxml')
    preload_script = soup.find('script', id='__PRELOADED_DATA__')
    
    if preload_script and preload_script.string:
        try:
            import json
            data = json.loads(preload_script.string)
            return data
        except Exception as e:
            print(f"解析 JSON 数据失败: {e}")
            return None
    return None


def extract_main_content(html: str) -> BeautifulSoup:
    """提取正文容器（优先 <main>，否则全页）"""
    soup = BeautifulSoup(html, 'lxml')
    main = soup.find('main')
    if main:
        return BeautifulSoup(str(main), 'lxml')
    return soup


def extract_visible_text(soup: BeautifulSoup) -> List[Dict[str, Any]]:
    """提取可见文本节点（h1, h2, h3, p, li, table）"""
    sections = []
    section_path = []
    current_text = ""
    
    # 过滤标签：导航、页脚、捐赠、脚注、社交链接、脚本/样式
    for tag in soup.find_all(['script', 'style', 'nav', 'footer']):
        tag.decompose()
    
    # 查找所有相关元素
    all_elements = soup.find_all(['h1', 'h2', 'h3', 'p', 'li', 'table'])
    
    # 如果找不到标准标签，尝试更宽松的提取（div, article, section 等）
    if len(all_elements) == 0:
        # 尝试查找包含文本的其他容器
        all_elements = soup.find_all(['div', 'article', 'section', 'main'])
        # 在这些容器中查找文本节点
        for container in all_elements:
            # 检查是否包含有意义的内容
            text = container.get_text(strip=True)
            if len(text) > 20:  # 至少 20 个字符才认为有意义
                # 查找容器内的段落和标题
                inner_p = container.find_all(['p', 'h1', 'h2', 'h3'])
                if inner_p:
                    all_elements.extend(inner_p)
    
    # 按文档顺序处理元素
    processed_count = 0
    filtered_count = 0
    
    for elem in all_elements:
        if not is_visible_element(elem):
            filtered_count += 1
            continue
        
        processed_count += 1
        tag_name = elem.name
        
        # 处理标题：更新路径
        if tag_name in ['h1', 'h2', 'h3']:
            if current_text:
                sections.append({
                    'section_path': section_path.copy(),
                    'text': clean_text(current_text)
                })
                current_text = ""
            
            title_text = clean_text(elem.get_text())
            if title_text:
                # 更新路径：h1/h2 重置，h3 追加
                if tag_name == 'h1':
                    section_path = [title_text]
                elif tag_name == 'h2':
                    section_path = section_path[:1] if section_path else []
                    section_path.append(title_text)
                elif tag_name == 'h3':
                    if len(section_path) < 2:
                        section_path = section_path[:1] if section_path else []
                    section_path = section_path[:2]
                    section_path.append(title_text)
        
        # 处理段落和列表项
        elif tag_name in ['p', 'li']:
            text = clean_text(elem.get_text())
            if text and len(text) > 5:  # 至少 5 个字符
                current_text += text + " "
        
        # 处理表格：转纯文本，单元格以 " | " 分隔
        elif tag_name == 'table':
            rows = []
            for tr in elem.find_all('tr'):
                cells = [clean_text(td.get_text()) for td in tr.find_all(['td', 'th'])]
                if cells:
                    rows.append(" | ".join(cells))
            if rows:
                table_text = "\n".join(rows)
                current_text += table_text + " "
        
        # 处理 div/article/section：提取其中的文本
        elif tag_name in ['div', 'article', 'section']:
            # 只处理没有嵌套其他容器的简单 div
            if not elem.find(['div', 'article', 'section']):
                text = clean_text(elem.get_text())
                if text and len(text) > 10:  # 至少 10 个字符
                    current_text += text + " "
    
    # 添加最后一段
    if current_text:
        sections.append({
            'section_path': section_path.copy(),
            'text': clean_text(current_text)
        })
    
    # 如果仍然没有内容，尝试提取所有可见文本（最后手段）
    if len(sections) == 0:
        all_text = soup.get_text(separator=' ', strip=True)
        if len(all_text) > 50:
            sections.append({
                'section_path': [],
                'text': all_text
            })
    
    return sections


def is_visible_element(elem: Tag) -> bool:
    """判断元素是否可见（过滤捐赠、社交链接等）"""
    # 检查元素是否有文本内容
    text = elem.get_text(strip=True)
    if not text or len(text) < 3:
        return False
    
    # 检查 class 和 id
    classes = elem.get('class', [])
    elem_id = elem.get('id', '')
    
    hidden_keywords = [
        'donate', 'donation', 'footer', 'nav', 'social', 
        'share', 'sidebar', 'ad', 'advertisement', 'menu',
        'header', 'cookie', 'privacy', 'terms'
    ]
    
    class_str = ' '.join(classes).lower() if isinstance(classes, list) else str(classes).lower()
    id_str = str(elem_id).lower()
    
    for keyword in hidden_keywords:
        if keyword in class_str or keyword in id_str:
            return False
    
    # 检查父元素（但不要过于严格）
    parent = elem.parent
    if parent:
        parent_classes = parent.get('class', [])
        parent_id = parent.get('id', '')
        parent_class_str = ' '.join(parent_classes).lower() if isinstance(parent_classes, list) else str(parent_classes).lower()
        parent_id_str = str(parent_id).lower()
        
        # 只过滤明确的隐藏区域
        for keyword in ['footer', 'nav', 'sidebar', 'ad']:
            if keyword in parent_class_str or keyword in parent_id_str:
                return False
    
    return True


def chunk_text(sections: List[Dict[str, Any]], min_chars: int = 200, max_chars: int = 800) -> List[Dict[str, Any]]:
    """分块文本：200-800字，按段落聚合，不拆分句子中的 Devanagari/非 ASCII"""
    chunks = []
    
    for section in sections:
        text = section['text']
        section_path = section['section_path']
        
        if len(text) <= max_chars:
            # 单段足够小，直接作为一个块
            chunks.append({
                'section_path': section_path,
                'text': text,
                'char_count': len(text)
            })
        else:
            # 需要拆分，按句号、换行等自然边界分割
            # 保留 Unicode 字符（如 Devanagari）
            sentences = re.split(r'([.!?。！？]\s+|[\n]{2,})', text)
            current_chunk = ""
            
            for sentence in sentences:
                if len(current_chunk) + len(sentence) <= max_chars:
                    current_chunk += sentence
                else:
                    if current_chunk and len(current_chunk) >= min_chars:
                        chunks.append({
                            'section_path': section_path,
                            'text': clean_text(current_chunk),
                            'char_count': len(current_chunk)
                        })
                    current_chunk = sentence
            
            # 处理最后一块
            if current_chunk and len(current_chunk) >= min_chars:
                chunks.append({
                    'section_path': section_path,
                    'text': clean_text(current_chunk),
                    'char_count': len(current_chunk)
                })
    
    return chunks


def deduplicate_chunks(chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """去重相同段落（基于 text 内容）"""
    seen = set()
    unique_chunks = []
    
    for chunk in chunks:
        text_hash = hashlib.md5(chunk['text'].encode('utf-8')).hexdigest()
        if text_hash not in seen:
            seen.add(text_hash)
            unique_chunks.append(chunk)
    
    return unique_chunks


def extract_country_from_query(query: str) -> str:
    """从查询中提取国家名或别名"""
    country_aliases = {
        'india': ['印度', 'india', 'indian'],
        'nepal': ['尼泊尔', 'nepal', 'nepalese'],
        'cambodia': ['柬埔寨', 'cambodia', 'cambodian'],
        'sri-lanka': ['斯里兰卡', 'sri lanka', 'sri lankan', 'srilanka'],
        'bangladesh': ['孟加拉', 'bangladesh', 'bangladeshi']
    }
    
    query_lower = query.lower()
    for country, aliases in country_aliases.items():
        for alias in aliases:
            if alias.lower() in query_lower:
                return country
    
    return None


def matches_special_pattern(query: str) -> bool:
    """检查问题是否匹配专项规则模式"""
    # 模式：(?=.*(什么|哪些|有何))(.*(字母|字符|符号|script))
    pattern1 = r'(?=.*(什么|哪些|有何)).*(字母|字符|符号|script)'
    if re.search(pattern1, query):
        return True
    
    # 相机代问法：(相机|摄像|camera).*(类型|代|质量)
    pattern2 = r'(相机|摄像|camera).*(类型|代|质量)'
    if re.search(pattern2, query):
        return True
    
    return False


def extract_marathi_letters(text: str) -> List[str]:
    """从文本中提取 Marathi 特有字母（专项规则）"""
    # 查找模式：Marathi.*letter\s+(\S+).*(not found in Hindi|only|unique)
    pattern = r'Marathi.*letter\s+([^\s]+).*(not found in Hindi|only|unique|Hindi 不用|特有)'
    matches = re.findall(pattern, text, re.IGNORECASE)
    letters = [m[0] for m in matches]
    return letters


def extract_shitcam_info(text: str) -> str:
    """从文本中提取 shitcam 相关信息（专项规则）"""
    # 查找包含 shitcam 的描述
    if 'shitcam' in text.lower():
        # 提取相关描述词
        sentences = re.split(r'[.!?。！？]', text)
        shitcam_sentences = [s for s in sentences if 'shitcam' in s.lower()]
        return '. '.join(shitcam_sentences[:2])  # 返回前两句
    return None
