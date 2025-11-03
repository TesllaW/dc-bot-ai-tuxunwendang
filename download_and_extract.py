"""下载HTML并提取数据"""
import requests
from pathlib import Path
from bs4 import BeautifulSoup
import re
import json
from datetime import datetime
import sys
import io

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def download_html(url: str, output_file: str):
    """下载HTML并保存"""
    print(f"下载HTML: {url}")
    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    })
    
    response = session.get(url, timeout=30)
    response.raise_for_status()
    
    html_file = Path(output_file)
    with open(html_file, 'w', encoding='utf-8') as f:
        f.write(response.text)
    
    print(f"HTML已保存到: {html_file}")
    print(f"HTML长度: {len(response.text)} 字符")
    return html_file

def extract_from_html(html_file: Path, url: str, country: str):
    """从HTML提取数据（静默模式，无输出）"""
    try:
        with open(html_file, 'r', encoding='utf-8') as f:
            html = f.read()
        
        soup = BeautifulSoup(html, 'html.parser')
        viewer_body = soup.select_one('.ne-viewer-body')
        if not viewer_body:
            return []
    except Exception:
        return []
    
    elements = []
    for child in viewer_body.children:
        if hasattr(child, 'name'):
            elements.append(child)
    
    # 移除 print 语句，避免 stdout 关闭错误
    # print(f"找到 {len(elements)} 个子元素")
    
    records = []
    current_step = None
    current_module_index = 0
    current_module_texts = []
    
    i = 0
    while i < len(elements):
        elem = elements[i]
        tag_name = elem.name if hasattr(elem, 'name') else ''
        
        # 检查是否是步骤标题
        if tag_name == 'ne-h1':
            text = elem.get_text(strip=True)
            # 支持多种格式：第1步、第 1 步、第2.1步等
            step_match = re.match(r'^(第\s*[\d一二三四五六七八九十]+(?:\.[\d]+)?\s*步)[\s\-—–]+(.+)', text)
            if not step_match:
                # 也支持单独的"第X步"格式
                step_match_single = re.match(r'^(第\s*[\d一二三四五六七八九十]+(?:\.[\d]+)?\s*步)', text)
                if step_match_single:
                    step_match = (step_match_single.group(1), '')
            # 也支持"第一部分"、"第二部分"格式
            if not step_match:
                part_match = re.match(r'^(第\s*[\d一二三四五六七八九十]+(?:\.[\d]+)?\s*部分)[：:\s\-—–]+(.+)', text)
                if part_match:
                    step_match = part_match
            # 支持英文格式：Step 1、Step 2、Part 1、Part 2
            if not step_match:
                step_en = re.match(r'^(Step\s*[\d一二三四五六七八九十]+)[\s\-—–]+(.+)', text, re.I)
                if step_en:
                    step_num = step_en.group(1).strip()
                    step_desc = step_en.group(2).strip() if step_en.group(2) else ''
                    # 转换为中文格式
                    step_match = (f"第{step_num.replace('Step', '').replace('step', '').strip()}步", step_desc)
            if not step_match:
                part_en = re.match(r'^(Part\s*[\d一二三四五六七八九十]+)[\s\.:\s\-—–]+(.+)', text, re.I)
                if part_en:
                    part_num = part_en.group(1).strip()
                    part_desc = part_en.group(2).strip() if part_en.group(2) else ''
                    # 转换为中文格式
                    step_match = (f"第{part_num.replace('Part', '').replace('part', '').strip()}部分", part_desc)
            # 支持纯数字格式：1 - xxx, 2 - xxx（用于塞尔维亚等）
            if not step_match:
                num_step = re.match(r'^(\d+)\s*[-–—]\s*(.+)', text)
                if num_step:
                    step_num = num_step.group(1)
                    step_desc = num_step.group(2).strip()
                    step_match = (f"第{step_num}步", step_desc)
            
            if step_match:
                if current_module_texts:
                    module_text = ' '.join(current_module_texts).strip()
                    if module_text and len(module_text) > 10:
                        if not re.match(r'^[A-Z0-9\s]+$', module_text):
                            records.append({
                                'step': current_step,
                                'module': f'模块{current_module_index}' if current_module_index > 0 else None,
                                'text': module_text,
                                'char_count': len(module_text)
                            })
                    current_module_texts = []
                
                # 提取步骤名称和描述（处理 tuple 和 match 对象）
                if isinstance(step_match, tuple):
                    step_name = step_match[0]
                    step_desc = step_match[1].strip() if len(step_match) > 1 and step_match[1] else ''
                else:
                    step_name = step_match.group(1)
                    step_desc = step_match.group(2).strip() if step_match.lastindex >= 2 and step_match.group(2) else ''
                
                current_step = step_name + (' - ' + step_desc if step_desc else '')
                current_module_index = 0
                i += 1
                continue
        
        # 检查是否是图片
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
            if current_module_texts:
                module_text = ' '.join(current_module_texts).strip()
                if module_text and len(module_text) > 10:
                    if not re.match(r'^[A-Z0-9\s]+$', module_text):
                        current_module_index += 1
                        records.append({
                            'step': current_step,
                            'module': f'模块{current_module_index}',
                            'text': module_text,
                            'char_count': len(module_text)
                        })
                current_module_texts = []
            i += 1
            continue
        
        # 提取文本
        if hasattr(elem, 'get_text'):
            text = elem.get_text(strip=True)
            if text and len(text.strip()) > 3:
                # 检查文本中是否包含步骤标题（即使不在ne-h1标签中）
                # 支持中文和英文格式
                step_in_text = None
                step_in_text_match = re.match(r'^(第[一二三四五六七八九十\d]+步)[：:\s\-—–]+(.+)', text)
                if step_in_text_match:
                    step_in_text = step_in_text_match
                
                if not step_in_text:
                    part_in_text_match = re.match(r'^(第[一二三四五六七八九十\d]+部分)[：:\s\-—–]+(.+)', text)
                    if part_in_text_match:
                        step_in_text = part_in_text_match
                
                if not step_in_text:
                    # 英文格式 Step 1, Part 1（更宽松的匹配）
                    step_en_match = re.match(r'^(Step\s*[\d]+)[\s\-—–\–]+(.+)', text, re.I)
                    if not step_en_match:
                        # 也匹配单独的 Step 1
                        step_en_match = re.match(r'^(Step\s*[\d]+)', text, re.I)
                        if step_en_match:
                            step_num = step_en_match.group(1).replace('Step', '').replace('step', '').strip()
                            step_desc = ''
                        else:
                            step_en_match = None
                    
                    if step_en_match:
                        if not step_desc:
                            step_num = step_en_match.group(1).replace('Step', '').replace('step', '').strip()
                            step_desc = step_en_match.group(2).strip() if step_en_match.lastindex >= 2 and step_en_match.group(2) else ''
                        else:
                            step_num = step_en_match.group(1).replace('Step', '').replace('step', '').strip()
                            step_desc = step_en_match.group(2).strip() if step_en_match.lastindex >= 2 and step_en_match.group(2) else ''
                        
                        # 转换为中文格式
                        class StepMatch:
                            def __init__(self, num, desc):
                                self.num = num
                                self.desc = desc
                                self._full = f"Step {num} - {desc}" if desc else f"Step {num}"
                            def group(self, idx):
                                if idx == 0:
                                    return self._full
                                elif idx == 1:
                                    return f"第{self.num}步"
                                elif idx == 2:
                                    return self.desc
                                return None
                        step_in_text = StepMatch(step_num, step_desc)
                
                if not step_in_text:
                    part_en_match = re.match(r'^(Part\s*[\d]+)[\s\.:\s\-—–\–]+(.+)', text, re.I)
                    if not part_en_match:
                        part_en_match = re.match(r'^(Part\s*[\d]+)', text, re.I)
                        if part_en_match:
                            part_num = part_en_match.group(1).replace('Part', '').replace('part', '').strip()
                            part_desc = ''
                        else:
                            part_en_match = None
                    
                    if part_en_match:
                        part_num = part_en_match.group(1).replace('Part', '').replace('part', '').strip()
                        part_desc = part_en_match.group(2).strip() if part_en_match.lastindex >= 2 and part_en_match.group(2) else ''
                        
                        class PartMatch:
                            def __init__(self, num, desc):
                                self.num = num
                                self.desc = desc
                                self._full = f"Part {num} - {desc}" if desc else f"Part {num}"
                            def group(self, idx):
                                if idx == 0:
                                    return self._full
                                elif idx == 1:
                                    return f"第{self.num}部分"
                                elif idx == 2:
                                    return self.desc
                                return None
                        step_in_text = PartMatch(part_num, part_desc)
                
                # 支持纯数字格式：1 - xxx, 2 - xxx（用于塞尔维亚等）
                if not step_in_text:
                    num_step_match = re.match(r'^(\d+)\s*[-–—]\s*(.+)', text)
                    if num_step_match:
                        step_num = num_step_match.group(1)
                        step_desc = num_step_match.group(2).strip()
                        class NumMatch:
                            def __init__(self, num, desc):
                                self.num = num
                                self.desc = desc
                                self._full = f"{num} - {desc}"
                            def group(self, idx):
                                if idx == 0:
                                    return self._full
                                elif idx == 1:
                                    return f"第{self.num}步"
                                elif idx == 2:
                                    return self.desc
                                return None
                        step_in_text = NumMatch(step_num, step_desc)
                
                if step_in_text:
                    if current_module_texts:
                        module_text = ' '.join(current_module_texts).strip()
                        if module_text and len(module_text) > 10:
                            if not re.match(r'^[A-Z0-9\s]+$', module_text):
                                records.append({
                                    'step': current_step,
                                    'module': f'模块{current_module_index}' if current_module_index > 0 else None,
                                    'text': module_text,
                                    'char_count': len(module_text)
                                })
                        current_module_texts = []
                    
                    # 提取步骤名称和描述
                    step_name = step_in_text.group(1)
                    step_desc = step_in_text.group(2) if step_in_text.group(2) else ''
                    # 如果描述很长，可能包含实际内容，需要拆分
                    if step_desc and len(step_desc) > 100:
                        # 描述很长，可能是"第一步：所有内容都在这里"
                        # 尝试找到下一个步骤并拆分
                        current_step = step_name + (' - ' + step_desc[:50] + '...' if len(step_desc) > 50 else '')
                        # 将描述内容添加到当前模块
                        current_module_texts.append(step_desc)
                    else:
                        current_step = step_name + (' - ' + step_desc.strip() if step_desc.strip() else '')
                        # 如果描述很短，添加到模块
                        if step_desc and len(step_desc) < 100:
                            current_module_texts.append(step_desc)
                    
                    current_module_index = 0
                    i += 1
                    continue
                
                if not re.match(r'^image.*\.png', text, re.I):
                    # 检查文本中是否包含步骤标题（可能在文本中间或末尾）
                    # 先检查文本末尾是否有步骤标题
                    step_at_end = None
                    # 匹配末尾的步骤标题：第X步、X - xxx 等格式
                    step_patterns = [
                        (r'第[一二三四五六七八九十\d]+步[：:]\s*(.+?)$', 'chinese_step'),
                        (r'(\d+)\s*[-–—]\s*(.+?)$', 'num_step'),
                        (r'(Step\s*\d+)[\s\-—–]+(.+?)$', 'step_en'),
                        (r'(Part\s*\d+)[\s\.:]+(.+?)$', 'part_en'),
                    ]
                    
                    for pattern, pattern_type in step_patterns:
                        match = re.search(pattern, text, re.I)
                        if match:
                            if pattern_type == 'chinese_step':
                                step_name = match.group(0).split('：')[0].split(':')[0]
                                step_at_end = {
                                    'step': step_name,
                                    'desc': match.group(1) if len(match.groups()) > 0 else '',
                                    'position': match.start()
                                }
                            elif pattern_type == 'num_step':
                                step_at_end = {
                                    'step': f"第{match.group(1)}步",
                                    'desc': match.group(2),
                                    'position': match.start()
                                }
                            elif pattern_type == 'step_en':
                                step_num = match.group(1).replace('Step', '').replace('step', '').strip()
                                step_at_end = {
                                    'step': f"第{step_num}步",
                                    'desc': match.group(2),
                                    'position': match.start()
                                }
                            elif pattern_type == 'part_en':
                                part_num = match.group(1).replace('Part', '').replace('part', '').strip()
                                step_at_end = {
                                    'step': f"第{part_num}部分",
                                    'desc': match.group(2),
                                    'position': match.start()
                                }
                            break
                    
                    # 如果文本末尾有步骤标题，分割文本
                    if step_at_end and step_at_end['position'] > 50:  # 步骤标题不在开头
                        # 前面的内容作为当前模块
                        before_step = text[:step_at_end['position']].strip()
                        if before_step and len(before_step) > 10:
                            if not re.match(r'^[A-Z0-9\s]+$', before_step):
                                current_module_texts.append(before_step)
                        
                        # 保存当前模块（如果有）
                        if current_module_texts:
                            module_text = ' '.join(current_module_texts).strip()
                            if module_text and len(module_text) > 10:
                                if not re.match(r'^[A-Z0-9\s]+$', module_text):
                                    records.append({
                                        'step': current_step if current_step else '第一步',
                                        'module': f'模块{current_module_index}' if current_module_index > 0 else None,
                                        'text': module_text,
                                        'char_count': len(module_text)
                                    })
                            current_module_texts = []
                        
                        # 设置新步骤
                        current_step = step_at_end['step'] + (' - ' + step_at_end['desc'].strip() if step_at_end['desc'].strip() else '')
                        current_module_index = 0
                        i += 1
                        continue
                    
                    # 检查文本中是否包含步骤标题（在中间）
                    step_in_middle = None
                    for pattern, pattern_type in step_patterns:
                        match = re.search(pattern, text)
                        if match and match.start() > 20:  # 不在开头
                            if pattern_type == 'chinese_step':
                                step_in_middle = {
                                    'step': match.group(0).split('：')[0].split(':')[0],
                                    'desc': match.group(1) if len(match.groups()) > 0 else '',
                                    'position': match.start()
                                }
                            elif pattern_type == 'num_step':
                                step_in_middle = {
                                    'step': f"第{match.group(1)}步",
                                    'desc': match.group(2),
                                    'position': match.start()
                                }
                            break
                    
                    # 如果文本中间有步骤标题，分割文本
                    if step_in_middle:
                        # 前面的内容
                        before_step = text[:step_in_middle['position']].strip()
                        if before_step and len(before_step) > 10:
                            current_module_texts.append(before_step)
                        
                        # 保存当前模块
                        if current_module_texts:
                            module_text = ' '.join(current_module_texts).strip()
                            if module_text and len(module_text) > 10:
                                if not re.match(r'^[A-Z0-9\s]+$', module_text):
                                    records.append({
                                        'step': current_step if current_step else '第一步',
                                        'module': f'模块{current_module_index}' if current_module_index > 0 else None,
                                        'text': module_text,
                                        'char_count': len(module_text)
                                    })
                            current_module_texts = []
                        
                        # 设置新步骤，后面的内容作为新步骤的第一个模块
                        current_step = step_in_middle['step'] + (' - ' + step_in_middle['desc'].strip() if step_in_middle['desc'].strip() else '')
                        current_module_index = 0
                        after_step = text[step_in_middle['position'] + len(step_in_middle['step']) + 1:].strip()
                        if after_step and len(after_step) > 10:
                            current_module_texts.append(after_step)
                        i += 1
                        continue
                    
                    # 排除步骤标题格式（但允许在文本中识别）
                    if not re.match(r'^第[一二三四五六七八九十\d]+步[：:]', text) and not re.match(r'^\d+\s*[-–—]\s*.+', text):
                        if not re.match(r'^[A-Z0-9\s\-]+$', text) or len(text) > 20:
                            # 练习地图 - 支持多种格式
                            ai_generated_pattern = re.search(r'「[^」]*[Aa][Ii][^」]*生成[^」]*」|「[^」]*[Aa][Ii][^」]*」', text)
                            if ai_generated_pattern or ('AI生成' in text):
                                if current_module_texts:
                                    module_text = ' '.join(current_module_texts).strip()
                                    if module_text and len(module_text) > 10 and not re.match(r'^[A-Z0-9\s]+$', module_text):
                                        current_module_index += 1
                                        records.append({
                                            'step': current_step,
                                            'module': f'模块{current_module_index}',
                                            'text': module_text,
                                            'char_count': len(module_text)
                                        })
                                    current_module_texts = []
                                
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
                                
                                map_text = text
                                if image_url:
                                    map_text = f"{text} [图片链接: {image_url}]"
                                current_module_index += 1
                                records.append({
                                    'step': current_step,
                                    'module': f'模块{current_module_index}',
                                    'text': map_text,
                                    'char_count': len(map_text)
                                })
                                i += 1
                                continue
                            
                            # 版权信息检测
                            copyright_pattern = re.search(r'(译对|译者)[^｜]*[｜|](.*?)(原文|©)', text)
                            has_copyright = ('译对' in text or '译者' in text) and ('Plonk' in text or '©' in text or '原文' in text)
                            
                            # 如果文本同时包含AI生成和版权信息，需要分开处理
                            if ai_generated_pattern and has_copyright:
                                # 先保存之前的模块内容
                                if current_module_texts:
                                    module_text = ' '.join(current_module_texts).strip()
                                    if module_text and len(module_text) > 10 and not re.match(r'^[A-Z0-9\s]+$', module_text):
                                        current_module_index += 1
                                        records.append({
                                            'step': current_step,
                                            'module': f'模块{current_module_index}',
                                            'text': module_text,
                                            'char_count': len(module_text)
                                        })
                                    current_module_texts = []
                                
                                # 提取AI生成部分
                                ai_part = ai_generated_pattern.group(0) if ai_generated_pattern else text.split('译者')[0].split('译对')[0].strip()
                                if ai_part:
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
                                    
                                    map_text = ai_part
                                    if image_url:
                                        map_text = f"{ai_part} [图片链接: {image_url}]"
                                    current_module_index += 1
                                    records.append({
                                        'step': current_step,
                                        'module': f'模块{current_module_index}',
                                        'text': map_text,
                                        'char_count': len(map_text)
                                    })
                                
                                # 提取版权信息部分
                                copyright_part = text
                                if ai_generated_pattern:
                                    copyright_part = text.replace(ai_generated_pattern.group(0), '').strip()
                                if copyright_part and ('译' in copyright_part or '©' in copyright_part):
                                    current_module_index += 1
                                    records.append({
                                        'step': current_step,
                                        'module': f'模块{current_module_index}',
                                        'text': copyright_part,
                                        'char_count': len(copyright_part)
                                    })
                                i += 1
                                continue
                            
                            if ai_generated_pattern or ('AI生成' in text):
                                if current_module_texts:
                                    module_text = ' '.join(current_module_texts).strip()
                                    if module_text and len(module_text) > 10 and not re.match(r'^[A-Z0-9\s]+$', module_text):
                                        current_module_index += 1
                                        records.append({
                                            'step': current_step,
                                            'module': f'模块{current_module_index}',
                                            'text': module_text,
                                            'char_count': len(module_text)
                                        })
                                    current_module_texts = []
                                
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
                                
                                map_text = text.strip()
                                if image_url:
                                    map_text = f"{text.strip()} [图片链接: {image_url}]"
                                current_module_index += 1
                                records.append({
                                    'step': current_step,
                                    'module': f'模块{current_module_index}',
                                    'text': map_text,
                                    'char_count': len(map_text)
                                })
                                i += 1
                                continue
                            
                            # 处理单独的版权信息（不包含AI生成）
                            if has_copyright and not ai_generated_pattern:
                                if current_module_texts:
                                    module_text = ' '.join(current_module_texts).strip()
                                    if module_text and len(module_text) > 10 and not re.match(r'^[A-Z0-9\s]+$', module_text):
                                        current_module_index += 1
                                        records.append({
                                            'step': current_step,
                                            'module': f'模块{current_module_index}',
                                            'text': module_text,
                                            'char_count': len(module_text)
                                        })
                                    current_module_texts = []
                                
                                current_module_index += 1
                                records.append({
                                    'step': current_step,
                                    'module': f'模块{current_module_index}',
                                    'text': text.strip(),
                                    'char_count': len(text.strip())
                                })
                                i += 1
                                continue
                            
                            current_module_texts.append(text.strip())
        
        i += 1
    
    # 保存最后一个模块
    if current_module_texts:
        module_text = ' '.join(current_module_texts).strip()
        if module_text and len(module_text) > 10:
            if not re.match(r'^[A-Z0-9\s]+$', module_text):
                records.append({
                    'step': current_step,
                    'module': f'模块{current_module_index + 1}' if current_module_index > 0 else None,
                    'text': module_text,
                    'char_count': len(module_text)
                })
    
    return records

def main():
    url = "https://www.yuque.com/chaofun/tuxun/austria"
    country = "austria"
    html_file = Path(f"{country}.html")
    
    # 如果HTML文件不存在，先下载
    if not html_file.exists():
        print("HTML文件不存在，请先运行 download_html_selenium.py")
        return
    
    # 提取数据
    records = extract_from_html(html_file, url, country)
    
    if not records:
        # print("\n[警告] 未提取到内容")
        return []
    
    # 注意：不在这里保存，由调用者决定保存位置
    # 返回 records 列表供调用者处理
    return records

if __name__ == '__main__':
    main()

