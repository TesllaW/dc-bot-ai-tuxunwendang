# 删除所有 Plonkit 语料数据的脚本
Write-Host "正在删除 Plonkit 语料数据..." -ForegroundColor Yellow

# 步骤1: 关闭可能使用索引的 Python 进程
Write-Host "`n检查并关闭使用索引的 Python 进程..." -ForegroundColor Cyan
$pythonProcesses = Get-Process python -ErrorAction SilentlyContinue
if ($pythonProcesses) {
    Write-Host "发现 $($pythonProcesses.Count) 个 Python 进程，正在关闭..." -ForegroundColor Yellow
    $pythonProcesses | Stop-Process -Force
    Start-Sleep -Seconds 2
    Write-Host "Python 进程已关闭" -ForegroundColor Green
} else {
    Write-Host "未发现运行中的 Python 进程" -ForegroundColor Green
}

# 步骤2: 删除索引目录
Write-Host "`n删除 index 目录..." -ForegroundColor Cyan
if (Test-Path "index") {
    Remove-Item -Recurse -Force "index"
    Write-Host "已删除 index 目录" -ForegroundColor Green
} else {
    Write-Host "index 目录不存在" -ForegroundColor Gray
}

# 步骤3: 删除处理后的数据
Write-Host "`n删除处理后的数据..." -ForegroundColor Cyan
if (Test-Path "data\chunked.jsonl") {
    Remove-Item -Force "data\chunked.jsonl"
    Write-Host "已删除 data\chunked.jsonl" -ForegroundColor Green
} else {
    Write-Host "data\chunked.jsonl 不存在" -ForegroundColor Gray
}

# 步骤4: 删除原始数据
Write-Host "`n删除原始数据..." -ForegroundColor Cyan
if (Test-Path "data\raw") {
    Remove-Item -Recurse -Force "data\raw"
    Write-Host "已删除 data\raw 目录" -ForegroundColor Green
} else {
    Write-Host "data\raw 目录不存在" -ForegroundColor Gray
}

Write-Host "`n所有 Plonkit 语料数据已删除完成！" -ForegroundColor Green
Write-Host "现在可以开始使用中文版本的语料重新训练了。" -ForegroundColor Cyan

