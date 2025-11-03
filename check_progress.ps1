# 批量处理进度检查脚本
Write-Host "=== 批量处理实时进度 ===" -ForegroundColor Cyan
Write-Host ""

$total = 132
$countryFiles = Get-ChildItem data\raw\*.jsonl -ErrorAction SilentlyContinue | 
    Where-Object { $_.Name -notin @('plonkit_guide_intro.jsonl', 'tuxun_intro.jsonl') }

$count = ($countryFiles | Measure-Object).Count
$progress = [math]::Round(($count / $total) * 100, 1)

Write-Host "已完成: $count / $total ($progress%)" -ForegroundColor Green
Write-Host ""

# 检查进程
$proc = Get-Process python -ErrorAction SilentlyContinue | 
    Where-Object { 
        try { 
            $cmd = (Get-CimInstance Win32_Process -Filter "ProcessId = $($_.Id)").CommandLine
            $cmd -like "*batch_download*" 
        } catch { $false } 
    }

if ($proc) {
    $runtime = (Get-Date) - $proc.StartTime
    Write-Host "处理状态: 正在运行中 (运行时间: $($runtime.ToString('mm'))分$($runtime.ToString('ss'))秒)" -ForegroundColor Green
} else {
    Write-Host "处理状态: 未检测到运行中的进程" -ForegroundColor Yellow
}

Write-Host ""

if ($countryFiles) {
    Write-Host "最新处理的10个国家:" -ForegroundColor Yellow
    $countryFiles | 
        Sort-Object LastWriteTime -Descending | 
        Select-Object -First 10 | 
        ForEach-Object { 
            $lines = (Get-Content $_.FullName -ErrorAction SilentlyContinue | Measure-Object -Line).Lines
            $time = $_.LastWriteTime.ToString('HH:mm:ss')
            $size = [math]::Round($_.Length/1KB, 1)
            Write-Host "  $($_.Name.PadRight(25)) $lines 行  $size KB  $time" 
        }
}

Write-Host ""

# 检查 HTML 文件（正在下载中的）
$htmlFiles = Get-ChildItem *.html -ErrorAction SilentlyContinue | 
    Where-Object { $_.LastWriteTime -gt (Get-Date).AddMinutes(-5) } | 
    Sort-Object LastWriteTime -Descending

if ($htmlFiles) {
    Write-Host "最近下载的 HTML 文件（可能是正在处理的）:" -ForegroundColor Cyan
    $htmlFiles | Select-Object -First 3 | ForEach-Object {
        $name = $_.BaseName
        $time = $_.LastWriteTime.ToString('HH:mm:ss')
        Write-Host "  $name.html - $time"
    }
}

Write-Host ""
Write-Host "提示: 运行此脚本可以实时查看进度" -ForegroundColor Gray

