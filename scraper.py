"""数据抓取脚本"""
import json
import time
import argparse
import requests
import sys
import io
from pathlib import Path
from datetime import datetime
from typing import List

# 设置输出编码为 UTF-8（Windows 兼容）
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
from utils import (
    extract_main_content, extract_visible_text, 
    extract_preloaded_data,
    generate_id, chunk_text, deduplicate_chunks
)
from utils_json import extract_from_json_data


class PlonkitScraper:
    def __init__(self, rate_limit: float = 1.0, max_retries: int = 3):
        self.rate_limit = rate_limit
        self.max_retries = max_retries
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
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
                return response.text
            except Exception as e:
                if attempt < self.max_retries - 1:
                    print(f"  重试 {attempt + 1}/{self.max_retries}: {url}")
                    time.sleep(2 ** attempt)  # 指数退避
                else:
                    raise Exception(f"抓取失败 {url}: {e}")
    
    def scrape_country(self, country: str) -> List[dict]:
        """抓取单个国家页"""
        url = f"https://www.plonkit.net/{country}"
        print(f"抓取: {url}")
        
        html = self.fetch_page(url)
        print(f"  HTML 长度: {len(html)} 字符")
        
        # 优先尝试从 JSON 数据提取（更可靠）
        json_data = extract_preloaded_data(html)
        if json_data:
            print("  从 JSON 数据提取内容...")
            sections = extract_from_json_data(json_data, country, url)
            print(f"  从 JSON 提取到 {len(sections)} 个原始段落")
        else:
            # 回退到 HTML 解析
            print("  未找到 JSON 数据，尝试 HTML 解析...")
            soup = extract_main_content(html)
            sections = extract_visible_text(soup)
            print(f"  从 HTML 提取到 {len(sections)} 个原始段落")
        
        # 分块
        chunks = chunk_text(sections)
        chunks = deduplicate_chunks(chunks)
        print(f"  分块后: {len(chunks)} 个块")
        
        # 生成记录
        records = []
        for chunk in chunks:
            record = {
                'id': generate_id(url, chunk['section_path'], chunk['text']),
                'url': url,
                'country': country,
                'section_path': chunk['section_path'],
                'text': chunk['text'],
                'char_count': chunk['char_count'],
                'captured_at': datetime.now().isoformat()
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


def normalize_country_name(country: str) -> str:
    """将国家名转换为 URL slug 格式"""
    # 转换为小写
    country = country.lower().strip()
    # 替换空格为连字符
    country = country.replace(' ', '-')
    # 处理特殊字符
    replacements = {
        'são tomé and príncipe': 'sao-tome-and-principe',
        'sri lanka': 'sri-lanka',
        'south korea': 'south-korea',
        'north macedonia': 'north-macedonia',
        'south africa': 'south-africa',
        'united kingdom': 'united-kingdom',
        'united states': 'united-states',
        'united arab emirates': 'united-arab-emirates',
        'the gambia': 'gambia',
        'dominican republic': 'dominican-republic',
    }
    return replacements.get(country, country)


def load_countries_from_file(file_path: Path) -> List[str]:
    """从文件加载国家列表"""
    countries = []
    if file_path.exists():
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                country = line.strip()
                if country:
                    countries.append(normalize_country_name(country))
    return countries


def main():
    parser = argparse.ArgumentParser(description='抓取 Plonkit 国家页')
    parser.add_argument(
        '--countries', 
        nargs='+',
        default=None,
        help='国家列表（空格分隔）'
    )
    parser.add_argument(
        '--countries-file',
        type=Path,
        default=None,
        help='包含国家列表的文件路径（每行一个国家）'
    )
    parser.add_argument(
        '--output-dir',
        default='data/raw',
        help='输出目录'
    )
    parser.add_argument(
        '--skip-existing',
        action='store_true',
        help='跳过已存在的文件'
    )
    
    args = parser.parse_args()
    output_dir = Path(args.output_dir)
    
    # 确定要抓取的国家列表
    if args.countries_file:
        countries = load_countries_from_file(args.countries_file)
        print(f"从文件加载了 {len(countries)} 个国家")
    elif args.countries:
        countries = [normalize_country_name(c) for c in args.countries]
    else:
        # 默认国家列表
        countries = ['india', 'nepal', 'cambodia', 'sri-lanka', 'bangladesh']
    
    scraper = PlonkitScraper()
    
    total = len(countries)
    success = 0
    failed = 0
    
    print(f"\n开始抓取 {total} 个国家...\n")
    
    for i, country in enumerate(countries, 1):
        output_path = output_dir / f"{country}.jsonl"
        
        # 跳过已存在的文件
        if args.skip_existing and output_path.exists():
            print(f"[{i}/{total}] 跳过: {country} (文件已存在)")
            continue
        
        try:
            print(f"[{i}/{total}] 抓取: {country}")
            records = scraper.scrape_country(country)
            
            if records:
                scraper.save_records(records, output_path)
                success += 1
                print(f"  [成功] {len(records)} 个片段\n")
            else:
                print(f"  [警告] 未提取到内容\n")
                failed += 1
        except Exception as e:
            print(f"  [失败] {e}\n")
            failed += 1
            continue
    
    print("=" * 60)
    print(f"抓取完成！")
    print(f"  成功: {success} 个国家")
    print(f"  失败: {failed} 个国家")
    print(f"  总计: {total} 个国家")
    print("=" * 60)


if __name__ == '__main__':
    main()
