param(
    [string]$AssemblyPath,
    [string[]]$Patterns
)
$ErrorActionPreference = "Stop"
$cecil = "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\IDE\Extensions\Microsoft\CodeCoverage.Console\Mono.Cecil.dll"
[void][System.Reflection.Assembly]::LoadFrom($cecil)
$asm = [Mono.Cecil.ModuleDefinition]::ReadModule($AssemblyPath)

function Dump-Type {
    param($Type)
    foreach ($m in $Type.Methods) {
        $full = $Type.FullName + "::" + $m.Name
        foreach ($pat in $Patterns) {
            if ($full.IndexOf($pat, [StringComparison]::OrdinalIgnoreCase) -ge 0) {
                Write-Host ("=== {0} RVA=0x{1:X} ===" -f $full, $m.RVA)
                if ($m.HasBody) {
                    foreach ($ins in $m.Body.Instructions) {
                        Write-Host ("IL_{0:X4}: {1} {2}" -f $ins.Offset, $ins.OpCode, $ins.Operand)
                    }
                } else {
                    Write-Host "(no body)"
                }
                break
            }
        }
    }
    foreach ($nested in $Type.NestedTypes) { Dump-Type $nested }
}

foreach ($t in $asm.Types) { Dump-Type $t }
