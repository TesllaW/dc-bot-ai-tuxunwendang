"""下载阿尔巴尼亚的 HTML 文件"""
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
import time
from pathlib import Path

url = "https://www.yuque.com/chaofun/tuxun/austria"
output_file = "austria.html"

print(f"下载 HTML: {url}")

chrome_options = Options()
chrome_options.add_argument('--headless')
chrome_options.add_argument('--no-sandbox')
chrome_options.add_argument('--disable-dev-shm-usage')
chrome_options.add_argument('--lang=zh-CN')

service = Service(ChromeDriverManager().install())
driver = webdriver.Chrome(service=service, options=chrome_options)

try:
    driver.get(url)
    print("等待页面加载...")
    time.sleep(8)
    
    html = driver.page_source
    
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html)
    
    print(f"HTML 已保存到: {output_file}")
    print(f"HTML 长度: {len(html)} 字符")
    
finally:
    driver.quit()

