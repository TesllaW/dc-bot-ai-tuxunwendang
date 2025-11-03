"""分析奥地利和塞尔维亚的问题"""
from bs4 import BeautifulSoup
import re

for country in ['austria', 'serbia']:
    html_file = f'{country}.html'
    jsonl_file = f'data/raw/{country}.jsonl'
    
    print(f"\n=== {country.upper()} ===")
    
    # 检查 JSONL
    with open(jsonl_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()
        print(f"JSONL 记录数: {len(lines)}")
        
        if lines:
            first = json.loads(lines[0].strip())
            print(f"第一条 section_path: {first.get('section_path')}")
            print(f"第一条文本长度: {len(first.get('text', ''))}")
    
    # 检查 HTML
    try:
        with open(html_file, 'r', encoding='utf-8') as f:
            html = f.read()
        
        soup = BeautifulSoup(html, 'html.parser')
        viewer = soup.select_one('.ne-viewer-body')
        
        if viewer:
            elements = [e for e in viewer.children if hasattr(e, 'name')]
            print(f"HTML 元素数: {len(elements)}")
            
            # 查找步骤标题
            step_patterns = [
                r'第一步',
                r'第二步',
                r'第三步',
                r'第四步',
                r'Step\s*\d',
                r'Part\s*\d',
                r'^\d+\s*[-–]',
            ]
            
            found_steps = []
            for elem in elements[:20]:
                if hasattr(elem, 'get_text'):
                    text = elem.get_text(strip=True)
                    for pattern in step_patterns:
                        if re.search(pattern, text):
                            found_steps.append(f"{elem.name}: {text[:60]}")
                            break
            
            print(f"找到的步骤标题（前5个）:")
            for step in found_steps[:5]:
                print(f"  {step}")
    except FileNotFoundError:
        print(f"HTML 文件不存在: {html_file}")
    except Exception as e:
        print(f"错误: {e}")

