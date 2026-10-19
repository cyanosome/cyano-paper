# convert_dot_to_docx.ps1
param (
    [string]$SourceDot = "$PSScriptRoot\sig-ms2023.dot",
    [string]$TargetDocx = "$PSScriptRoot\ipsj_sig.docx"
)

$ErrorActionPreference = "Stop"
Write-Host "Word テンプレート変換を開始: $SourceDot -> $TargetDocx"

if (-not (Test-Path $SourceDot)) {
    Write-Error "変換元ファイルが見つかりません: $SourceDot"
    exit 1
}

$word = $null
$doc = $null
try {
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0 # wdAlertsNone

    $doc = $word.Documents.Open($SourceDot)
    # 16 = wdFormatXMLDocument (.docx)
    $doc.SaveAs2($TargetDocx, 16)
    Write-Host "変換成功: $TargetDocx"
}
catch {
    Write-Error "Word変換中にエラーが発生しました: $_"
    exit 1
}
finally {
    if ($doc -ne $null) {
        $doc.Close([ref]0) # wdDoNotSaveChanges
        [System.Runtime.InteropServices.Marshal]::ReleaseComObject($doc) | Out-Null
    }
    if ($word -ne $null) {
        $word.Quit()
        [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
    }
    [System.GC]::Collect()
    [System.GC]::WaitForPendingFinalizers()
}
