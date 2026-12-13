# Attempt NSIS data block decompression using .NET DeflateStream
$file = "C:\Users\admin\AppData\Local\Temp\7ZipSfx.000\WPS365Edu_office_12.1.0.29670_xiezuo_5.57.0_x64_30.12013.exe"
$out  = "C:\Users\admin\AppData\Local\Temp\reverse\pen\wps_extract_attempt.txt"

$lines = New-Object System.Collections.Generic.List[string]
function wl($s) { $lines.Add($s) }

wl("=== NSIS Extraction Attempt (.NET DeflateStream) ===")
wl("Target: $file")
wl("")

# Read PE header to find image end
$fs = [System.IO.File]::OpenRead($file)
try {
    $hdr = New-Object byte[] 64
    $fs.Read($hdr, 0, 64) | Out-Null
    $peOff = [BitConverter]::ToUInt32($hdr, 0x3C)
    $fs.Seek([long]$peOff, [System.IO.SeekOrigin]::Begin) | Out-Null
    $peHdr = New-Object byte[] 248
    $fs.Read($peHdr, 0, 248) | Out-Null
    # NumberOfSections at peOff+6 (2 bytes)
    $numSections = [BitConverter]::ToUInt16($peHdr, 6)
    # SizeOfOptionalHeader at peOff+20 (2 bytes)
    $sizeOptHdr = [BitConverter]::ToUInt16($peHdr, 20)
    # SizeOfImage at peOff+60 (4 bytes) in optional header
    $offsetSizeOfImage = 6 + 2 + $sizeOptHdr + 60  # approx
    # Actually optional header starts at peOff+24 (after COFF header)
    $optHdrStart = $peOff + 24
    $sizeOfImageOff = $optHdrStart + 60
    $fs.Seek([long]$sizeOfImageOff, [System.IO.SeekOrigin]::Begin) | Out-Null
    $sizeOfImageBuf = New-Object byte[] 4
    $fs.Read($sizeOfImageBuf, 0, 4) | Out-Null
    $sizeOfImage = [BitConverter]::ToUInt32($sizeOfImageBuf, 0)
    wl("NumberOfSections: $numSections")
    wl("SizeOfImage: 0x$($sizeOfImage.ToString('X8')) ($sizeOfImage bytes)")
    wl("PE image ends at file offset: 0x$($sizeOfImage.ToString('X8'))")  # SizeOfImage is virtual, but for EXE the raw data roughly maps
} finally {
    $fs.Close()
}

wl("")
wl("Attempting DeflateStream decompression from PE image end...")

# NSIS data starts after PE image. Try to decompress from offset SizeOfImage
$startOffset = $sizeOfImage
$fs2 = [System.IO.File]::OpenRead($file)
try {
    $fs2.Seek([long]$startOffset, [System.IO.SeekOrigin]::Begin) | Out-Null
    $remaining = $fs2.Length - $startOffset
    wl("Bytes remaining after PE image: $remaining")
    
    # Try DeflateStream (raw deflate)
    $deflateBuf = New-Object byte[] 10MB
    $deflateStream = New-Object System.IO.Compression.DeflateStream($fs2, [System.IO.Compression.CompressionMode]::Decompress)
    try {
        $ms = New-Object System.IO.MemoryStream
        $deflateStream.CopyTo($ms) | Out-Null
        $decompressed = $ms.ToArray()
        wl("DeflateStream decompression SUCCESS: $($decompressed.Length) bytes decompressed")
        $outPath = "C:\Users\admin\AppData\Local\Temp\reverse\pen\wps_nsis_deflated.bin"
        [System.IO.File]::WriteAllBytes($outPath, $decompressed)
        wl("Written: $outPath")
    } catch {
        wl("DeflateStream decompression FAILED: $($_.Exception.Message)")
    } finally {
        $deflateStream.Dispose()
    }
} finally {
    $fs2.Close()
}

wl("")
wl("Attempting zlib-wrapped DeflateStream decompression...")

# Try with zlib wrapper (System.IO.Compression.ZLib mode isn't directly available in .NET 4.x,
# but we can try DeflateStream with the data starting after a 2-byte zlib header)
$fs3 = [System.IO.File]::OpenRead($file)
try {
    $fs3.Seek([long]$startOffset, [System.IO.SeekOrigin]::Begin) | Out-Null
    # Read first 2 bytes as potential zlib header
    $zlibHdr = New-Object byte[] 2
    $fs3.Read($zlibHdr, 0, 2) | Out-Null
    $cmf = $zlibHdr[0]
    $flg = $zlibHdr[1]
    $cm = $cmf -band 0x0F
    $cinfo = $cmf -shr 4
    $cmName = if ($cm -eq 8) { "deflate" } else { "unknown" }
    wl("Zlib header check: CMF=0x$($cmf.ToString('X2')) FLG=0x$($flg.ToString('X2')) CM=$cm ($cmName)")
    
    if ($cm -eq 8) {
        # Skip zlib header (2 bytes) and try DeflateStream on the rest
        $fs3.Seek([long]($startOffset + 2), [System.IO.SeekOrigin]::Begin) | Out-Null
        $zlibStream = New-Object System.IO.Compression.DeflateStream($fs3, [System.IO.Compression.CompressionMode]::Decompress)
        try {
            $ms = New-Object System.IO.MemoryStream
            $zlibStream.CopyTo($ms) | Out-Null
            $decompressed = $ms.ToArray()
            wl("Zlib+DeflateStream decompression SUCCESS: $($decompressed.Length) bytes decompressed")
            $outPath = "C:\Users\admin\AppData\Local\Temp\reverse\pen\wps_nsis_zlib_deflated.bin"
            [System.IO.File]::WriteAllBytes($outPath, $decompressed)
            wl("Written: $outPath")
        } catch {
            wl("Zlib+DeflateStream decompression FAILED: $($_.Exception.Message)")
        } finally {
            $zlibStream.Dispose()
        }
    }
} finally {
    $fs3.Close()
}

wl("")
wl("=== Extraction Summary ===")
wl("7z: NOT available in environment")
wl("innounp: NOT available in environment")
wl("Network: NOT available (cannot download tools)")
wl(".NET DeflateStream: attempted, see results above")
wl("")
wl("Manual extraction commands (run after installing 7-Zip or innounp):")
wl("  7z x ""<target file>"" -o""C:\Users\admin\AppData\Local\Temp\reverse\pen\wps_extracted\""")
wl("  innounp -x ""<target file>"" -d""C:\Users\admin\AppData\Local\Temp\reverse\pen\wps_extracted\""")

$lines | Out-File -FilePath $out -Encoding utf8
Write-Host "Written: $out"
$lines | ForEach-Object { Write-Host $_ }
