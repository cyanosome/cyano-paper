# build.ps1 - Windowsローカル用 Pandoc ビルドスクリプト
$ErrorActionPreference = "Stop"

$OutputDir = "dist"
$OutputFile = "$OutputDir\paper_draft.docx"

if (-not (Test-Path $OutputDir)) {
    New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null
}

# Pandoc の存在確認
$pandoc = Get-Command pandoc -ErrorAction SilentlyContinue
if (-not $pandoc) {
    Write-Warning "Pandoc がシステムに見つかりません。"
    Write-Host "ローカルでビルドする場合は、管理者 PowerShell で以下を実行してインストールしてください：" -ForegroundColor Yellow
    Write-Host "  winget install JohnMacFarlane.Pandoc" -ForegroundColor Cyan
    Write-Host "また、GitHub に push すると GitHub Actions CI で自動ビルドされます。" -ForegroundColor Green
    exit 1
}

$srcFiles = @(
    "src\00_abstract.md",
    "src\01_introduction.md",
    "src\02_related_work.md",
    "src\03_proposed_method.md",
    "src\04_implementation.md",
    "src\05_evaluation.md",
    "src\06_conclusion.md"
)

# ファイル存在チェック
foreach ($f in $srcFiles) {
    if (-not (Test-Path $f)) {
        Write-Error "ソースファイルが見つかりません: $f"
        exit 1
    }
}

Write-Host "Pandoc ビルドを開始します..." -ForegroundColor Cyan

$pandocArgs = @(
    $srcFiles
    "--from=markdown+east_asian_line_breaks+table_captions"
    "--to=docx"
    "--output=$OutputFile"
    "--reference-doc=templates\ipsj_sig.docx"
    "--citeproc"
    "--bibliography=bib\references.bib"
    "--csl=bib\ipsj.csl"
)

# pandoc-crossref が利用可能か確認
$crossref = Get-Command pandoc-crossref -ErrorAction SilentlyContinue
if ($crossref) {
    $pandocArgs += "--filter=pandoc-crossref"
    $pandocArgs += "-M"
    $pandocArgs += "crossrefYaml=config\crossref_config.yaml"
    $pandocArgs += "-M"
    $pandocArgs += "autoEqnLabels=true"
} else {
    Write-Warning "pandoc-crossref フィルタが見つからないため、標準機能のみでビルドします。"
}

& pandoc @pandocArgs

if ($LASTEXITCODE -eq 0 -and (Test-Path $OutputFile)) {
    Write-Host "`nビルド成功！ 成果物: $OutputFile" -ForegroundColor Green
} else {
    Write-Error "ビルドに失敗しました。"
    exit 1
}
