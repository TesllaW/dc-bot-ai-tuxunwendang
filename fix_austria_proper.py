"""正确修复奥地利：准确提取步骤描述"""
import json
import re
from pathlib import Path
from datetime import datetime

def fix_austria():
    jsonl_file = Path('data/raw/austria.jsonl')
    
    # 读取现有记录（如果有），或从HTML读取
    with open(jsonl_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    # 如果已经是分割后的，从HTML重新读取原始文本
    if len(lines) > 1:
        html_file = Path('austria.html')
        if html_file.exists():
            from bs4 import BeautifulSoup
            with open(html_file, 'r', encoding='utf-8') as f:
                html = f.read()
            soup = BeautifulSoup(html, 'html.parser')
            viewer = soup.select_one('.ne-viewer-body')
            if viewer:
                # 移除脚本和样式标签
                for script in viewer(["script", "style", "img"]):
                    script.decompose()
                # 获取文本，但排除图片的alt文本
                text = viewer.get_text(separator=' ', strip=False)
                # 清理：移除明显的HTML标签残留文本（如全大写字母单词、特殊格式等）
                lines = text.split('\n')
                cleaned_lines = []
                for line in lines:
                    line = line.strip()
                    if line:
                        # 跳过明显的图片描述或HTML残留（全大写、特殊格式等）
                        if not re.match(r'^[A-Z\s\d\.,:;!?\-]{10,}$', line):  # 不是全大写长文本
                            if not re.match(r'^[A-Z]{2,}\s+[A-Z]+', line):  # 不是"WORD WORD"格式
                                if len(line) > 5:  # 过滤太短的片段
                                    cleaned_lines.append(line)
                text = ' '.join(cleaned_lines)
            else:
                print("未找到HTML内容")
                return False
        else:
            print("HTML文件不存在")
            return False
    else:
        record = json.loads(lines[0].strip())
        text = record['text']
    
    # 获取URL和country
    url = 'https://www.yuque.com/chaofun/tuxun/austria'
    country = 'austria'
    if len(lines) > 0:
        first_record = json.loads(lines[0].strip())
        url = first_record.get('url', url)
        country = first_record.get('country', country)
    
    # 查找所有步骤标题
    # 格式：第一步：描述词 内容...
    # 例如：第一步：辨识奥地利 奥地利采用...
    # 描述词通常是2-8个字符的短词，后面跟着空格和实际内容
    step_pattern = r'第[一二三四五六七八九十\d]+步[：:]\s*([^\s]+(?:\s+[^\s]+){0,2}?)(?:\s+)(.+?)(?=第[一二三四五六七八九十\d]+步[：:]|$)'
    matches = list(re.finditer(step_pattern, text, re.DOTALL))
    
    if not matches:
        print("未找到步骤标题")
        return False
    
    records = []
    
    for i, match in enumerate(matches):
        step_title_full = match.group(0)
        step_desc_raw = match.group(1).strip() if match.lastindex >= 1 else ''
        step_content_raw = match.group(2).strip() if match.lastindex >= 2 else ''
        
        # 提取步骤名称
        step_name_match = re.match(r'^(第[一二三四五六七八九十\d]+步)[：:]', step_title_full)
        if not step_name_match:
            continue
        
        step_name = step_name_match.group(1)
        
        # 提取描述（应该是短词，2-12字符）
        # 例如："辨识奥地利"、"地区与州的线索"、"聚焦"、"地图与资源"
        step_desc = step_desc_raw.strip()
        
        # 如果描述太长（>15字符），可能是提取错误，尝试重新提取
        if len(step_desc) > 15:
            # 重新尝试：匹配第一个空格前的内容
            after_colon = step_title_full[len(step_name_match.group(0)):].strip()
            first_space = after_colon.find(' ')
            if first_space > 0 and first_space <= 12:
                step_desc = after_colon[:first_space].strip()
                step_content_raw = after_colon[first_space:].strip()
        
        # 如果内容以描述开头（重复），移除重复部分
        step_content = step_content_raw
        if step_content.startswith(step_desc):
            step_content = step_content[len(step_desc):].strip()
        
        current_step = step_name + (' - ' + step_desc if step_desc else '')
        
        # 按段落分割内容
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

if __name__ == '__main__':
    fix_austria()

