"""专门修复奥地利和塞尔维亚的问题"""
import json
import re
from pathlib import Path
from bs4 import BeautifulSoup
from datetime import datetime

def fix_austria():
    """修复奥地利：分割包含多个步骤的大文本块"""
    jsonl_file = Path('data/raw/austria.jsonl')
    
    with open(jsonl_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    # 如果是多行JSONL，合并第一行的完整文本（原始未分割的）
    if len(lines) > 1:
        # 已经是分割后的，需要从HTML重新提取
        html_file = Path('austria.html')
        if html_file.exists():
            from bs4 import BeautifulSoup
            with open(html_file, 'r', encoding='utf-8') as f:
                html = f.read()
            soup = BeautifulSoup(html, 'html.parser')
            viewer = soup.select_one('.ne-viewer-body')
            if viewer:
                text = viewer.get_text(separator=' ', strip=False)
            else:
                print("未找到HTML内容")
                return False
        else:
            print("HTML文件不存在，无法重新提取")
            return False
    else:
        record = json.loads(lines[0].strip())
        text = record['text']
    
    # 查找所有步骤标题 - 格式：第一步：描述 内容...
    # 匹配：第一步：描述 后面的内容到下一个步骤或结尾
    step_pattern = r'第[一二三四五六七八九十\d]+步[：:]\s*([^\s]+(?:\s+[^\s]+){0,2})?(?:\s+)(.+?)(?=第[一二三四五六七八九十\d]+步[：:]|$)'
    matches = list(re.finditer(step_pattern, text, re.DOTALL))
    
    if not matches:
        print("未找到步骤标题")
        return False
    
    records = []
    url = record['url']
    country = record['country']
    
    for i, match in enumerate(matches):
        # 完整匹配文本
        full_match = match.group(0)
        
        # 提取步骤名称
        step_name_match = re.match(r'^(第[一二三四五六七八九十\d]+步)[：:]', full_match)
        if not step_name_match:
            continue
            
        step_name = step_name_match.group(1)
        
        # 提取描述（冒号后第一个短词或短语）
        after_colon = full_match[len(step_name_match.group(0)):].strip()
        
        # 描述通常是2-10个字符的短词（如"辨识奥地利"、"地区与州的线索"、"聚焦"、"地图与资源"）
        # 格式："第一步：辨识奥地利 奥地利采用..." 
        # 关键：描述后通常跟着重复的词语（如"辨识奥地利 奥地利采用"），或者跟着双空格
        
        # 先尝试匹配到第一个明显分隔（双空格或换行）
        desc_match = re.match(r'^([^\s\n]{2,12}?)(?:\s{2,}|\n)', after_colon)
        
        if desc_match:
            step_desc = desc_match.group(1).strip()
        else:
            # 检查是否有重复词语模式："描述词 描述词开头的内容"
            # 例如："辨识奥地利 奥地利采用" -> "辨识奥地利"
            # 匹配：第一个词（2-12字符），然后是空格，然后如果下一个词以相同开头，停止
            
            # 方法1：匹配第一个空格前的词（2-12字符）
            first_space = after_colon.find(' ')
            if first_space > 1 and first_space <= 12:
                potential_desc = after_colon[:first_space].strip()
                remaining_after_space = after_colon[first_space+1:].strip()
                
                # 检查是否重复（如"辨识奥地利 奥地利"）
                if remaining_after_space.startswith(potential_desc[:len(potential_desc)//2]):
                    step_desc = potential_desc
                else:
                    step_desc = potential_desc
            else:
                # 方法2：如果没有空格，取前10个字符
                step_desc = after_colon[:10].strip() if len(after_colon) > 10 else after_colon.strip()
        
        # 提取步骤内容（描述后的所有内容）
        desc_len = len(step_desc)
        remaining = after_colon[desc_len:].strip()
        
        # 如果剩余内容以描述开头（重复），移除重复部分
        # 例如："辨识奥地利 奥地利采用..." -> "奥地利采用..."
        if remaining.startswith(step_desc):
            step_content = remaining[len(step_desc):].strip()
        elif remaining.startswith(step_desc[:len(step_desc)//2]):
            # 部分重复（如"辨识奥地利 奥地利"）
            step_content = remaining[len(step_desc[:len(step_desc)//2]):].strip()
        else:
            step_content = remaining
        
        current_step = step_name + (' - ' + step_desc if step_desc else '')
        
        # 按模块分割内容（以段落或长空格分隔）
        # 避免分割太细，合并短段落
        paragraphs = []
        for para in re.split(r'\s{2,}|\n', step_content):
            para = para.strip()
            if para and len(para) > 10:
                if not re.match(r'^[A-Z0-9\s\-]+$', para) or len(para) > 50:
                    paragraphs.append(para)
        
        module_index = 0
        for para in paragraphs:
            module_index += 1
            records.append({
                'step': current_step,
                'module': f'模块{module_index}' if module_index > 0 else None,
                'text': para,
                'char_count': len(para)
            })
    
    # 保存
    with open(jsonl_file, 'w', encoding='utf-8') as f:
        for r in records:
            json_record = {
                'id': f"yuque_{country}_html_{abs(hash(r['text'][:50])) % 100000}",
                'url': url,
                'country': country,
                'section_path': [r['step']] + ([r['module']] if r.get('module') else []),
                'text': r['text'],
                'char_count': r['char_count'],
                'captured_at': datetime.now().isoformat(),
                'source': 'yuque_html'
            }
            f.write(json.dumps(json_record, ensure_ascii=False) + '\n')
    
    print(f"奥地利: 生成 {len(records)} 条记录")
    return True

def fix_serbia():
    """修复塞尔维亚：识别文本中的数字格式步骤标题"""
    jsonl_file = Path('data/raw/serbia.jsonl')
    
    records = []
    with open(jsonl_file, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip():
                record = json.loads(line.strip())
                records.append(record)
    
    # 重新处理，识别步骤标题
    new_records = []
    current_step = None
    current_module_index = 0
    
    for record in records:
        text = record['text']
        
        # 检查文本末尾是否有步骤标题
        step_match = re.search(r'(\d+)\s*[-–—]\s*(.+?)$', text)
        
        if step_match:
            # 保存之前的内容
            if current_step:
                # 处理前面的内容（如果有）
                pass
            
            # 提取步骤信息
            step_num = step_match.group(1)
            step_desc = step_match.group(2).strip()
            current_step = f"第{step_num}步 - {step_desc}"
            current_module_index = 0
            
            # 前面的内容
            before_step = text[:step_match.start()].strip()
            if before_step and len(before_step) > 10:
                if not re.match(r'^[A-Z0-9\s]+$', before_step):
                    current_module_index += 1
                    new_records.append({
                        'id': f"yuque_serbia_html_{abs(hash(before_step[:50])) % 100000}",
                        'url': record['url'],
                        'country': record['country'],
                        'section_path': [current_step, f'模块{current_module_index}'],
                        'text': before_step,
                        'char_count': len(before_step),
                        'captured_at': datetime.now().isoformat(),
                        'source': 'yuque_html'
                    })
        else:
            # 普通内容
            if current_step:
                current_module_index += 1
                new_records.append({
                    'id': record['id'],
                    'url': record['url'],
                    'country': record['country'],
                    'section_path': [current_step, f'模块{current_module_index}'],
                    'text': text,
                    'char_count': record['char_count'],
                    'captured_at': datetime.now().isoformat(),
                    'source': 'yuque_html'
                })
            else:
                # 第一个步骤（未识别到的）
                current_step = '第一步'
                current_module_index += 1
                new_records.append({
                    'id': record['id'],
                    'url': record['url'],
                    'country': record['country'],
                    'section_path': [current_step, f'模块{current_module_index}'],
                    'text': text,
                    'char_count': record['char_count'],
                    'captured_at': datetime.now().isoformat(),
                    'source': 'yuque_html'
                })
    
    # 保存
    with open(jsonl_file, 'w', encoding='utf-8') as f:
        for r in new_records:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    
    print(f"塞尔维亚: 生成 {len(new_records)} 条记录")
    return True

if __name__ == '__main__':
    print("修复奥地利...")
    fix_austria()
    
    print("\n修复塞尔维亚...")
    fix_serbia()
    
    print("\n完成!")

