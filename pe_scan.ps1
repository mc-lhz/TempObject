param([string[]]$Paths)

foreach ($p in $Paths) {
    if (-not (Test-Path $p)) { Write-Host "文件不存在: $p"; continue }
    $bytes = [System.IO.File]::ReadAllBytes($p)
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
    Write-Host ("=== PE 分析: {0} ===" -f $p)
    Write-Host ("签名: {0}  机器: 0x{1:X4} ({2})  节区: {3}" -f $sig, $machine, $machname, $secs)
    Write-Host ("可选头魔数: 0x{0:X4} ({1})" -f $magic, (if ($magic -eq 0x20b) {"PE32+"} else {"PE32"}))
    Write-Host ("入口点 RVA: 0x{0:X8}" -f $entry)
    Write-Host ("CLR 目录 RVA: 0x{0:X8} {1}" -f $clr, $kind)
    Write-Host ""
}
