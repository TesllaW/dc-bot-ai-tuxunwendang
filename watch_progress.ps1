# 实时查看批量处理进度
while ($true) {
    Clear-Host
    Write-Host "=== 批量处理实时进度 ===" -ForegroundColor Cyan
    Write-Host ""
    
    if (Test-Path "current_processing.txt") {
        $progress = Get-Content current_processing.txt
        Write-Host "当前正在处理: " -NoNewline
        Write-Host "$($progress[0])" -ForegroundColor Green
        Write-Host "进度: $($progress[1])" -ForegroundColor Yellow
    } else {
        Write-Host "进度文件不存在" -ForegroundColor Yellow
    }
    
    Write-Host ""
    $count = (Get-ChildItem data\raw\*.jsonl -ErrorAction SilentlyContinue | 
        Where-Object { $_.Name -notin @('plonkit_guide_intro.jsonl', 'tuxun_intro.jsonl') } | 
        Measure-Object).Count
    Write-Host "已完成: $count / 132"
    
    Write-Host ""
    if (Test-Path "batch_extract_status.log") {
        Write-Host "最新状态（最后5行）:" -ForegroundColor Cyan
        Get-Content batch_extract_status.log -Tail 5
    }
    
    Write-Host ""
    Write-Host "按 Ctrl+C 退出监控" -ForegroundColor Gray
    Start-Sleep -Seconds 5
}

