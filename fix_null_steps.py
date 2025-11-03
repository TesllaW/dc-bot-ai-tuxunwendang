"""修复所有 section_path 包含 null 的文件"""
import json
from pathlib import Path
from download_and_extract import extract_from_html
from datetime import datetime

# 需要修复的文件列表（从 grep 结果）
files_to_fix = [
    'reunion', 'pitcairn-islands', 'guam', 'antarctica', 'iraq', 
    'united-states', 'switzerland', 'serbia', 'sao-tome-and-principe',
    'rwanda', 'romania', 'philippines', 'norway', 'nigeria', 'namibia',
    'luxembourg', 'lesotho', 'lebanon', 'greece', 'denmark', 'canada', 'belgium'
]

def load_country_url(country_name):
    """从国家列表获取 URL"""
    with open('plonkit_countries_complete.json', 'r', encoding='utf-8') as f:
        countries = json.load(f)
    for country in countries:
        if country.get('name') == country_name:
            return country.get('url', '')
    return f"https://www.yuque.com/chaofun/tuxun/{country_name}"

def fix_file(country_name):
    """修复单个文件"""
    jsonl_file = Path(f'data/raw/{country_name}.jsonl')
    html_file = Path(f'{country_name}.html')
    
    if not jsonl_file.exists():
        return False
    
    # 检查是否有 null 步骤
    has_null = False
    with open(jsonl_file, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip():
                record = json.loads(line.strip())
                if record.get('section_path') and None in record.get('section_path', []):
                    has_null = True
                    break
    
    if not has_null:
        return True  # 无需修复
    
    # 如果 HTML 不存在，需要下载
    if not html_file.exists():
        print(f"  {country_name}: HTML 文件不存在，跳过")
        return False
    
    # 重新提取
    url = load_country_url(country_name)
    records = extract_from_html(html_file, url, country_name)
    
    if not records:
        return False
    
    # 保存
    with open(jsonl_file, 'w', encoding='utf-8') as f:
        for record in records:
            json_record = {
                'id': f"yuque_{country_name}_html_{abs(hash(record['text'][:50])) % 100000}",
                'url': url,
                'country': country_name,
                'section_path': [record['step']] + ([record['module']] if record.get('module') else []),
                'text': record['text'],
                'char_count': record['char_count'],
                'captured_at': datetime.now().isoformat(),
                'source': 'yuque_html'
            }
            f.write(json.dumps(json_record, ensure_ascii=False) + '\n')
    
    return True

if __name__ == '__main__':
    print(f"修复 {len(files_to_fix)} 个文件...\n")
    
    success = 0
    failed = 0
    
    for country_name in files_to_fix:
        print(f"处理: {country_name}...", end=' ')
        if fix_file(country_name):
            success += 1
            print("✓")
        else:
            failed += 1
            print("✗")
    
    print(f"\n完成: 成功 {success}, 失败 {failed}")

