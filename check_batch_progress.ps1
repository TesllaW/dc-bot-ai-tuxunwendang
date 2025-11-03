# 批量处理进度检查脚本
Write-Host "=== Plonk It 批量处理进度 ===" -ForegroundColor Cyan
Write-Host ""

$total = 132
$count = (Get-ChildItem data\raw\*.jsonl -ErrorAction SilentlyContinue | Measure-Object).Count
$progress = [math]::Round(($count / $total) * 100, 1)

Write-Host "已完成: $count / $total ($progress%)" -ForegroundColor Green
Write-Host ""

if ($count -gt 0) {
    Write-Host "最新生成的10个文件:" -ForegroundColor Yellow
    Get-ChildItem data\raw\*.jsonl | 
        Sort-Object LastWriteTime -Descending | 
        Select-Object -First 10 | 
        ForEach-Object { 
            $size = [math]::Round($_.Length/1KB, 2)
            $time = $_.LastWriteTime.ToString('HH:mm:ss')
            Write-Host "  $($_.Name.PadRight(35)) $size KB  $time" 
        }
}

Write-Host ""
$process = Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -eq "" }
if ($process) {
    Write-Host "处理状态: 正在运行中" -ForegroundColor Green
    Write-Host "  Python 进程数: $($process.Count)"
} else {
    Write-Host "处理状态: 未检测到运行中的进程" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "提示: 可以重复运行此脚本查看最新进度" -ForegroundColor Gray

