# templates/customize_reference_docx.ps1
# Pandoc公式仕様に準拠したクリーンな reference.docx に IPSJ 研究会スタイルを適用する

$ErrorActionPreference = "Stop"

$baseDocx = "$PSScriptRoot\pandoc_default.docx"
$targetDocx = "$PSScriptRoot\ipsj_sig.docx"

# 1. Pandoc からクリーンな default reference.docx を出力
& pandoc -o $baseDocx --print-default-data-file reference.docx

Write-Host "IPSJ スタイルの移植を開始します: $targetDocx"

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0

try {
    $doc = $word.Documents.Open($baseDocx)

    # ページサイズ設定 (A4: 210mm x 297mm)
    $doc.PageSetup.PageWidth = 210 * 2.83465
    $doc.PageSetup.PageHeight = 297 * 2.83465

    # ページ余白設定（上: 22mm, 下: 25mm, 左: 17mm, 右: 17mm）
    # Wordの単位はポイント (1mm ≈ 2.83465 pt)
    $doc.PageSetup.TopMargin = 22 * 2.83465
    $doc.PageSetup.BottomMargin = 25 * 2.83465
    $doc.PageSetup.LeftMargin = 17 * 2.83465
    $doc.PageSetup.RightMargin = 17 * 2.83465

    # 2段組設定 (段間隔: 8.25mm ≈ 23.4pt)
    $doc.PageSetup.TextColumns.SetCount(2)
    $doc.PageSetup.TextColumns.Spacing = 8.25 * 2.83465

    # スタイル定数 (WdBuiltinStyle)
    # -1: wdStyleNormal, -2: wdStyleHeading1, -3: wdStyleHeading2, -4: wdStyleHeading3, -35: wdStyleCaption, -63: wdStyleTitle
    function Set-BuiltinStyleFont($styleId, $fontFarEast, $fontAscii, $sizePt, $bold=$false) {
        try {
            $s = $doc.Styles.Item([int]$styleId)
            if ($s) {
                $s.Font.NameFarEast = $fontFarEast
                $s.Font.NameAscii = $fontAscii
                $s.Font.Size = $sizePt
                $s.Font.Bold = [int]$bold
                Write-Host "[OK] 設定完了: $($s.NameLocal) ($sizePt pt, $fontFarEast / $fontAscii)"
            }
        } catch {
            Write-Warning "スタイル ID $styleId の設定エラー: $_"
        }
    }

    # 標準 (wdStyleNormal = -1): 本文 9pt, MS 明朝 / Century
    Set-BuiltinStyleFont -1 "MS 明朝" "Century" 9 $false

    # 見出し 1 (wdStyleHeading1 = -2): 10.5pt, MS ゴシック, 太字
    Set-BuiltinStyleFont -2 "MS ゴシック" "Arial" 10.5 $true

    # 見出し 2 (wdStyleHeading2 = -3): 9pt, MS ゴシック, 太字
    Set-BuiltinStyleFont -3 "MS ゴシック" "Arial" 9 $true

    # 見出し 3 (wdStyleHeading3 = -4): 9pt, MS ゴシック
    Set-BuiltinStyleFont -4 "MS ゴシック" "Arial" 9 $false

    # タイトル (wdStyleTitle = -63): 16pt, MS ゴシック, 太字
    Set-BuiltinStyleFont -63 "MS ゴシック" "Arial" 16 $true

    # キャプション (wdStyleCaption = -35): 8.5pt, MS ゴシック
    Set-BuiltinStyleFont -35 "MS ゴシック" "Arial" 8.5 $false

    # 脚注文字列 (wdStyleFootnoteText = -30): 8pt, MS 明朝
    Set-BuiltinStyleFont -30 "MS 明朝" "Century" 8 $false

    $doc.SaveAs2($targetDocx, 16) # 16 = wdFormatXMLDocument
    Write-Host "IPSJ スタイル移植完了: $targetDocx"
}
finally {
    if ($doc) {
        $doc.Close([ref]0)
        [System.Runtime.InteropServices.Marshal]::ReleaseComObject($doc) | Out-Null
    }
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
    [System.GC]::Collect()
    [System.GC]::WaitForPendingFinalizers()
}
