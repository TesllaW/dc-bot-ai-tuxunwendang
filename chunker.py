"""数据清洗与分块脚本"""
import json
import argparse
from pathlib import Path
from typing import List, Dict
from utils import chunk_text, deduplicate_chunks, clean_text


def load_jsonl(file_path: Path) -> List[Dict]:
    """加载 JSONL 文件"""
    records = []
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip():
                records.append(json.loads(line))
    return records


def process_chunks(records: List[Dict], min_chars: int = 200, max_chars: int = 800) -> List[Dict]:
    """处理分块：确保每个块在 200-800 字之间，合并相邻短段落"""
    # 第一步：合并相邻的短段落
    merged_records = []
    current_merge = None
    
    for i, record in enumerate(records):
        text = record['text']
        section_path = record['section_path']
        char_count = len(text)
        
        # 如果当前记录很短（<150字符），尝试合并
        if char_count < 150:
            if current_merge is None:
                # 开始新的合并
                current_merge = {
                    'id': record.get('id', f"merged_{i}"),
                    'url': record.get('url', ''),
                    'country': record.get('country', ''),
                    'section_path': section_path,
                    'text': text,
                    'char_count': char_count,
                    'captured_at': record.get('captured_at', ''),
                    'source': record.get('source', '')
                }
            else:
                # 尝试合并到当前块
                merged_text = current_merge['text'] + " " + text
                merged_count = len(merged_text)
                
                # 如果合并后不超过max_chars，继续合并
                if merged_count <= max_chars:
                    current_merge['text'] = merged_text
                    current_merge['char_count'] = merged_count
                else:
                    # 保存当前合并的块，开始新的合并
                    merged_records.append(current_merge)
                    current_merge = {
                        'id': record.get('id', f"merged_{i}"),
                        'url': record.get('url', ''),
                        'country': record.get('country', ''),
                        'section_path': section_path,
                        'text': text,
                        'char_count': char_count,
                        'captured_at': record.get('captured_at', ''),
                        'source': record.get('source', '')
                    }
        else:
            # 当前记录足够长，先保存之前的合并（如果有）
            if current_merge:
                merged_records.append(current_merge)
                current_merge = None
            
            # 如果已经在合理范围内，直接使用
            if min_chars <= char_count <= max_chars:
                merged_records.append(record)
            elif char_count > max_chars:
                    # 需要拆分
                    sections = [{
                        'section_path': section_path,
                        'text': text
                    }]
                    chunks = chunk_text(sections, min_chars, max_chars)
                    for idx, chunk in enumerate(chunks):
                        merged_records.append({
                            'id': f"{record.get('id', '')}_chunk{idx}" if chunks else record.get('id', ''),
                        'url': record.get('url', ''),
                        'country': record.get('country', ''),
                        'section_path': chunk['section_path'],
                        'text': chunk['text'],
                        'char_count': chunk['char_count'],
                        'captured_at': record.get('captured_at', ''),
                        'source': record.get('source', '')
                    })
            else:
                # 虽然短但超过150字符，直接保留
                merged_records.append(record)
    
    # 保存最后一个合并的块（如果有）
    if current_merge:
        merged_records.append(current_merge)
    
    # 第二步：对于仍然太短的块，尝试进一步合并
    final_chunks = []
    pending_short = None
    
    for record in merged_records:
        char_count = record['char_count']
        
        if char_count < min_chars:
            if pending_short is None:
                pending_short = record
            else:
                # 尝试合并
                merged_text = pending_short['text'] + " " + record['text']
                merged_count = len(merged_text)
                
                if merged_count <= max_chars:
                    pending_short['text'] = merged_text
                    pending_short['char_count'] = merged_count
                else:
                    # 无法合并，保存pending_short，开始新的pending
                    if pending_short['char_count'] >= 100:  # 至少100字符才保留
                        final_chunks.append(pending_short)
                    pending_short = record
        else:
            # 当前记录足够长
            if pending_short:
                if pending_short['char_count'] >= 100:
                    final_chunks.append(pending_short)
                pending_short = None
            final_chunks.append(record)
    
    # 保存最后一个pending（如果有）
    if pending_short and pending_short['char_count'] >= 100:
        final_chunks.append(pending_short)
    
    # 去重
    final_chunks = deduplicate_chunks(final_chunks)
    
    return final_chunks


def main():
    parser = argparse.ArgumentParser(description='清洗与分块数据')
    parser.add_argument(
        '--input-dir',
        default='data/raw',
        help='输入目录（包含 JSONL 文件）'
    )
    parser.add_argument(
        '--output',
        default='data/chunked.jsonl',
        help='输出 JSONL 文件路径'
    )
    parser.add_argument(
        '--min-chars',
        type=int,
        default=200,
        help='最小字符数'
    )
    parser.add_argument(
        '--max-chars',
        type=int,
        default=800,
        help='最大字符数'
    )
    
    args = parser.parse_args()
    input_dir = Path(args.input_dir)
    output_path = Path(args.output)
    
    # 加载所有 JSONL 文件
    all_records = []
    for jsonl_file in input_dir.glob('*.jsonl'):
        print(f"加载: {jsonl_file}")
        records = load_jsonl(jsonl_file)
        all_records.extend(records)
    
    print(f"总计 {len(all_records)} 条原始记录")
    
    # 处理分块
    chunks = process_chunks(all_records, args.min_chars, args.max_chars)
    print(f"处理后 {len(chunks)} 个块")
    
    # 保存
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        for chunk in chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + '\n')
    
    print(f"保存到: {output_path}")


if __name__ == '__main__':
    main()
