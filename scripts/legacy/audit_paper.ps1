# audit_paper.ps1 - 論文文字数・バジェット・ガバナンス監査スクリプト
#
# 使い方:
#   .\audit_paper.ps1
#   .\audit_paper.ps1 -Detailed

[CmdletBinding()]
param(
    [switch]$Detailed
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

# リポジトリルートへカレントディレクトリを移動
$RepoRoot = Resolve-Path "$PSScriptRoot\..\.."
Set-Location $RepoRoot

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  cyano-paper: 論文原稿バジェット＆ガバナンス監査" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

$srcDir = "src"
$configFile = "config/target_conf.yaml"

if (-not (Test-Path $srcDir)) {
    Write-Error "原稿ディレクトリ '$srcDir' が見つかりません。"
    exit 1
}

# 章定義とバジェット（目標文字数の下限・上限目安）
$chapters = @(
    @{ File = "00_abstract.md"; Name = "00 アブストラクト"; MinChars = 400;  MaxChars = 600;  TargetPage = 0.5 },
    @{ File = "01_introduction.md"; Name = "01 はじめに";     MinChars = 1500; MaxChars = 2000; TargetPage = 1.0 },
    @{ File = "02_related_work.md"; Name = "02 関連研究";     MinChars = 1200; MaxChars = 1600; TargetPage = 0.8 },
    @{ File = "03_proposed_method.md"; Name = "03 提案手法";   MinChars = 2500; MaxChars = 3200; TargetPage = 1.5 },
    @{ File = "04_implementation.md"; Name = "04 実装";       MinChars = 1000; MaxChars = 1400; TargetPage = 0.7 },
    @{ File = "05_evaluation.md"; Name = "05 実験と考察";     MinChars = 2000; MaxChars = 2800; TargetPage = 1.5 },
    @{ File = "06_conclusion.md"; Name = "06 おわりに";       MinChars = 800;  MaxChars = 1000; TargetPage = 0.5 }
)

$totalChars = 0
$totalLines = 0
$totalFigs = 0
$totalTbls = 0
$totalEqs = 0
$totalCites = 0

Write-Host "`n【章別ボリューム進捗】" -ForegroundColor Yellow
$formatStr = "{0,-18} | {1,8} 字 | {2,6} 行 | {3,9} | {4,10}"
Write-Host ($formatStr -f "章名", "文字数", "行数", "目標ページ", "バジェット判定") -ForegroundColor Gray
Write-Host ("-" * 65) -ForegroundColor Gray

$allLabels = @{
    Figs = [System.Collections.Generic.HashSet[string]]::new()
    Tbls = [System.Collections.Generic.HashSet[string]]::new()
    Eqs  = [System.Collections.Generic.HashSet[string]]::new()
}
$usedRefs = @{
    Figs = [System.Collections.Generic.HashSet[string]]::new()
    Tbls = [System.Collections.Generic.HashSet[string]]::new()
    Eqs  = [System.Collections.Generic.HashSet[string]]::new()
    Cites= [System.Collections.Generic.HashSet[string]]::new()
}

$terminologyViolations = @()
$prohibitedWords = @("本システム", "自作ツール", "我々の手法", "我々のアプローチ", "開発ツール", "です。", "ます。")

foreach ($ch in $chapters) {
    $filePath = Join-Path $srcDir $ch.File
    if (-not (Test-Path $filePath)) {
        Write-Host ($formatStr -f $ch.Name, "未作成", "-", "$($ch.TargetPage) P", "未着手") -ForegroundColor DarkGray
        continue
    }

    $rawContent = Get-Content -Path $filePath -Raw -Encoding utf8
    
    # コメントアウト（<!-- ... -->）やFrontmatter（--- ... ---）の除外（アブストラクト用）
    $cleanContent = $rawContent -replace '(?s)<!--.*?-->', ''
    if ($ch.File -eq "00_abstract.md") {
        # frontmatter の本文のみ抽出
        if ($cleanContent -match 'abstract:\s*\|\s*(.*?)(?=\n\w+:|\z)') {
            $cleanContent = $matches[1]
        }
    }

    # 改行や空白を除去した純粋文字数（日本語カウント）
    $contentNoWs = $cleanContent -replace '\s+', ''
    $charCount = $contentNoWs.Length
    $lines = ($cleanContent -split "`n").Count

    $totalChars += $charCount
    $totalLines += $lines

    # バジェット判定
    $status = ""
    $statusColor = "Green"
    if ($charCount -eq 0) {
        $status = "空ファイル"
        $statusColor = "DarkGray"
    } elseif ($charCount -lt $ch.MinChars) {
        $status = "不足 ($charCount / $($ch.MinChars))"
        $statusColor = "Yellow"
    } elseif ($charCount -gt $ch.MaxChars) {
        $status = "超過 ($charCount / $($ch.MaxChars))"
        $statusColor = "Red"
    } else {
        $status = "適正範疇"
        $statusColor = "Green"
    }

    Write-Host ($formatStr -f $ch.Name, $charCount, $lines, "$($ch.TargetPage) P", $status) -ForegroundColor $statusColor

    # 図表・数式の定義抽出
    # 図: {#fig:xxx}
    $figMatches = [regex]::Matches($rawContent, '\{#fig:([^}]+)\}')
    foreach ($m in $figMatches) { [void]$allLabels.Figs.Add($m.Groups[1].Value); $totalFigs++ }
    
    # 表: {#tbl:xxx}
    $tblMatches = [regex]::Matches($rawContent, '\{#tbl:([^}]+)\}')
    foreach ($m in $tblMatches) { [void]$allLabels.Tbls.Add($m.Groups[1].Value); $totalTbls++ }

    # 式: {#eq:xxx}
    $eqMatches = [regex]::Matches($rawContent, '\{#eq:([^}]+)\}')
    foreach ($m in $eqMatches) { [void]$allLabels.Eqs.Add($m.Groups[1].Value); $totalEqs++ }

    # 参照の抽出: @fig:xxx, @tbl:xxx, @eq:xxx, [@key]
    $refFigMatches = [regex]::Matches($rawContent, '@fig:([a-zA-Z0-9_\-]+)')
    foreach ($m in $refFigMatches) { [void]$usedRefs.Figs.Add($m.Groups[1].Value) }

    $refTblMatches = [regex]::Matches($rawContent, '@tbl:([a-zA-Z0-9_\-]+)')
    foreach ($m in $refTblMatches) { [void]$usedRefs.Tbls.Add($m.Groups[1].Value) }

    $refEqMatches = [regex]::Matches($rawContent, '@eq:([a-zA-Z0-9_\-]+)')
    foreach ($m in $refEqMatches) { [void]$usedRefs.Eqs.Add($m.Groups[1].Value) }

    $citeMatches = [regex]::Matches($rawContent, '\[@([a-zA-Z0-9_\-]+)\]')
    foreach ($m in $citeMatches) { [void]$usedRefs.Cites.Add($m.Groups[1].Value); $totalCites++ }

    # 用語統制チェック
    foreach ($bad in $prohibitedWords) {
        if ($cleanContent -match [regex]::Escape($bad)) {
            $terminologyViolations += @{
                File = $ch.File
                Word = $bad
            }
        }
    }
}

Write-Host ("-" * 65) -ForegroundColor Gray
$totalPageEst = [math]::Round($totalChars / 1800.0, 2)
Write-Host ("合計純粋文字数: {0} 字 (推定 {1} ページ / 上限 6.0 P)" -f $totalChars, $totalPageEst) -ForegroundColor Cyan
Write-Host ("要素数カウント: 図 {0} 点 / 表 {1} 点 / 数式 {2} 式 / 文献引用 {3} 箇所" -f $totalFigs, $totalTbls, $totalEqs, $totalCites) -ForegroundColor Gray

# ガバナンス・表記統制診断
Write-Host "`n【ガバナンス＆相互参照 診断結果】" -ForegroundColor Yellow

$hasWarning = $false

# 未定義の相互参照チェック
foreach ($figRef in $usedRefs.Figs) {
    if (-not $allLabels.Figs.Contains($figRef)) {
        Write-Host "  [!] 警告: 未定義の図参照 '@fig:$figRef' が本文中で使用されています。" -ForegroundColor Red
        $hasWarning = $true
    }
}
foreach ($tblRef in $usedRefs.Tbls) {
    if (-not $allLabels.Tbls.Contains($tblRef)) {
        Write-Host "  [!] 警告: 未定義の表参照 '@tbl:$tblRef' が本文中で使用されています。" -ForegroundColor Red
        $hasWarning = $true
    }
}
foreach ($eqRef in $usedRefs.Eqs) {
    if (-not $allLabels.Eqs.Contains($eqRef)) {
        Write-Host "  [!] 警告: 未定義の式参照 '@eq:$eqRef' が本文中で使用されています。" -ForegroundColor Red
        $hasWarning = $true
    }
}

# 用語統制違反
if ($terminologyViolations.Count -gt 0) {
    foreach ($v in $terminologyViolations) {
        Write-Host "  [!] 警告: 禁止用語または敬体 '$($v.Word)' が $($v.File) で検出されました。" -ForegroundColor Red
        $hasWarning = $true
    }
}

if (-not $hasWarning) {
    Write-Host "  [OK] 相互参照の欠損および禁止用語の検出はありませんでした。" -ForegroundColor Green
}

Write-Host "`n==========================================================" -ForegroundColor Cyan
Write-Host "  監査完了: docs/governance.md の基準に照らして執筆を進めてください" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan
