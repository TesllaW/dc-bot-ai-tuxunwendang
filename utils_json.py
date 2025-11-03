"""从 JSON 数据提取内容的工具函数"""
import json
from typing import List, Dict, Any


def extract_from_json_data(data: dict, country: str, url: str) -> List[Dict[str, Any]]:
    """从预加载的JSON数据中提取内容"""
    sections = []
    
    if not data or 'success' not in data or not data.get('success'):
        return sections
    
    public_data = data.get('data', {}).get('public', {})
    if not public_data:
        return sections
    
    # 提取标题
    title = public_data.get('title', '')
    
    # 提取步骤（steps）
    steps = public_data.get('steps', [])
    
    current_section_path = []
    
    for step in steps:
        step_title = step.get('title', '')
        step_kind = step.get('kind', '')
        
        if step_title:
            current_section_path = [title, step_title]
        
        # 处理 items
        items = step.get('items', [])
        for item in items:
            item_kind = item.get('kind', '')
            
            # 处理 divider（子标题）
            if item_kind == 'divider':
                divider_title = item.get('title', '')
                if divider_title:
                    current_section_path = [title, step_title, divider_title]
            
            # 处理 tip（包含文本内容）
            elif item_kind == 'tip':
                tip_data = item.get('data', {})
                text_list = tip_data.get('text', [])
                
                if text_list:
                    # 合并所有文本段落
                    combined_text = ' '.join(text_list)
                    sections.append({
                        'section_path': current_section_path.copy(),
                        'text': combined_text
                    })
            
            # 处理 centeredImage（可能包含说明）
            elif item_kind == 'centeredImage':
                # 通常只是图片，没有文本内容，跳过
                pass
        
        # 处理直接包含 data 的 tip（不在 items 中）
        if step_kind == 'tip' and 'data' in step:
            tip_data = step.get('data', {})
            text_list = tip_data.get('text', [])
            if text_list:
                combined_text = ' '.join(text_list)
                sections.append({
                    'section_path': current_section_path.copy(),
                    'text': combined_text
                })
    
    # 处理 Maps and resources（如果有）
    for step in steps:
        if step.get('kind') == 'map':
            map_title = step.get('title', '')
            map_text_list = step.get('text', [])
            if map_text_list:
                combined_text = ' '.join(map_text_list)
                sections.append({
                    'section_path': [title, map_title],
                    'text': combined_text
                })
    
    return sections
