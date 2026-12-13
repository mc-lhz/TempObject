# Scan embedded MZ signatures and verify valid PE headers
$file = "C:\Users\admin\AppData\Local\Temp\7ZipSfx.000\WPS365Edu_office_12.1.0.29670_xiezuo_5.57.0_x64_30.12013.exe"
$out  = "C:\Users\admin\AppData\Local\Temp\reverse\pen\wps_embedded_pe_scan.txt"

$lines = New-Object System.Collections.Generic.List[string]
function wl($s) { $lines.Add($s) }

wl("=== Embedded PE Scan (NSIS installer raw data) ===")
wl("Target: $file")

$fs = [System.IO.File]::OpenRead($file)
$candidates = @()
$buf = New-Object byte[] 4MB
$pos = [int64]0
while ($pos -lt $fs.Length) {
    $remain = $fs.Length - $pos
    $read = [math]::min($buf.Length, $remain)
    $n = $fs.Read($buf, 0, $read)
    if ($n -le 0) { break }
    $start = 0
    if ($pos -gt 0) { $start = [math]::max(0, $n - 4096) }
    for ($i = $start; $i -lt $n - 1; $i++) {
        if ($buf[$i] -eq 0x4D -and $buf[$i+1] -eq 0x5A) {
            $abs = $pos + $i
            $candidates += [int64]$abs
        }
    }
    $pos += [int64]$n
}
$fs.Close()

wl("Total MZ signatures found: $($candidates.Count)")
wl("")

# Verify each candidate has a valid PE header
$valid = @()
foreach ($off in $candidates) {
    try {
        $fs2 = [System.IO.File]::OpenRead($file)
        $fs2.Seek($off, [System.IO.SeekOrigin]::Begin) | Out-Null
        $hdr = New-Object byte[] 64
        $n = $fs2.Read($hdr, 0, 64)
        $fs2.Close()
        if ($n -ge 64 -and $hdr[0] -eq 0x4D -and $hdr[1] -eq 0x5A) {
            $peOff = [BitConverter]::ToUInt32($hdr, 0x3C)
            if ($peOff -lt 64) {
                $valid += [pscustomobject]@{ Offset=$off; Hex="0x"+$off.ToString('X8'); PEOffset=$peOff; ValidPE=$false }
            } else {
                $fs3 = [System.IO.File]::OpenRead($file)
                $fs3.Seek($off + [long]$peOff, [System.IO.SeekOrigin]::Begin) | Out-Null
                $sig = New-Object byte[] 4
                $fs3.Read($sig, 0, 4) | Out-Null
                $fs3.Close()
                $isPE = ($sig[0] -eq 0x50 -and $sig[1] -eq 0x45 -and $sig[2] -eq 0x00 -and $sig[3] -eq 0x00)
                $valid += [pscustomobject]@{ Offset=$off; Hex="0x"+$off.ToString('X8'); PEOffset=$peOff; ValidPE=$isPE }
            }
        }
    } catch {
        # skip
    }
}

wl("Candidates with valid PE header structure:")
$valid | Where-Object { $_.ValidPE -eq $true } | Format-Table Offset, Hex, PEOffset -AutoSize | Out-String | ForEach-Object { wl($_) }
$validCount = ($valid | Where-Object { $_.ValidPE -eq $true }).Count
wl("Valid embedded PE count: $validCount")
wl("")

# Try to extract the first valid embedded PE (besides offset 0 which is the NSIS stub itself)
$extractable = $valid | Where-Object { $_.ValidPE -eq $true -and $_.Offset -gt 0 } | Select-Object -First 10
if ($extractable.Count -gt 0) {
    wl("Attempting to extract first $($extractable.Count) embedded PE(s) to wps_embedded_exes\ ... ")
    $outDir = "C:\Users\admin\AppData\Local\Temp\reverse\pen\wps_embedded_exes"
    if (!(Test-Path $outDir)) { New-Item -ItemType Directory -Path $outDir | Out-Null }
    foreach ($e in $extractable) {
        $name = "embedded_" + $e.Hex.Substring(2) + ".exe"
        $dest = Join-Path $outDir $name
        try {
            $fsSrc = [System.IO.File]::OpenRead($file)
            $fsSrc.Seek($e.Offset, [System.IO.SeekOrigin]::Begin) | Out-Null
            # Try to read a reasonable chunk (up to 50MB) - actual size unknown
            $chunk = New-Object byte[] 50MB
            $read = $fsSrc.Read($chunk, 0, $chunk.Length)
            $fsSrc.Close()
            if ($read -gt 0) {
                $data = New-Object byte[] $read
                [System.Array]::Copy($chunk, $data, $read)
                [System.IO.File]::WriteAllBytes($dest, $data)
                wl("  Wrote $dest ($read bytes)")
            }
        } catch {
            wl("  FAILED to extract $($e.Hex): $($_.Exception.Message)")
        }
    }
} else {
    wl("No extractable embedded PE found (besides main stub at offset 0).")
}

$lines | Out-File -FilePath $out -Encoding utf8
Write-Host "Written: $out"
$lines | ForEach-Object { Write-Host $_ }
