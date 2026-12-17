# analyze_pe.ps1 - 快速检查 PE 文件的机器类型、CLR 标志、入口点、节区
param([string]$Path)
if (-not (Test-Path $Path)) { Write-Host "文件不存在: $Path"; exit 1 }
$bytes = [System.IO.File]::ReadAllBytes($Path)
if ($bytes.Length -lt 64) { Write-Host "文件太小"; exit 1 }
$pe = [BitConverter]::ToUInt32($bytes, 0x3C)
$sig = [System.Text.Encoding]::ASCII.GetString($bytes, $pe, 4)
$machine = [BitConverter]::ToUInt16($bytes, $pe+4)
$secs = [BitConverter]::ToUInt16($bytes, $pe+6)
$opt = $pe+24
$magic = [BitConverter]::ToUInt16($bytes, $opt)
$clroff = if ($magic -eq 0x20b) { 120 } else { 112 }
$entry = [BitConverter]::ToUInt32($bytes, $opt+16)
$clr = [BitConverter]::ToUInt32($bytes, $opt + $clroff)
$kind = if ($clr -ne 0) { "+CLR/.NET" } else { "-native" }
$machname = @{0x014c="i386";0x8664="x64";0x01c0="ARM";0xaa64="ARM64"}[$machine]
Write-Host "=== PE 分析: $Path ==="
Write-Host "签名: $sig  机器: 0x{0:X4} ({1})  节区: $secs" -f $machine,$machname
Write-Host "可选头魔数: 0x{0:X4} ({1})" -f $magic,(if ($magic -eq 0x20b){"PE32+"}else{"PE32"})
Write-Host "入口点 RVA: 0x{0:X8}" -f $entry
Write-Host "CLR 目录 RVA: 0x{0:X8} {1}" -f $clr,$kind
