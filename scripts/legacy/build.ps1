# build.ps1 - Windowsローカル用 Pandoc ビルドスクリプト
$ErrorActionPreference = "Continue"

if ($PSScriptRoot) {
    $RepoRoot = (Resolve-Path "$PSScriptRoot\..\..").Path
    Set-Location $RepoRoot
}

$OutputDir = "dist"
$OutputFile = "$OutputDir\paper_draft.docx"

if (-not (Test-Path $OutputDir)) {
    New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null
}

if (Test-Path "$env:LOCALAPPDATA\Pandoc\pandoc.exe") {
    $env:Path = "$env:LOCALAPPDATA\Pandoc;" + $env:Path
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

foreach ($f in $srcFiles) {
    if (-not (Test-Path $f)) {
        Write-Error "ソースファイルが見つかりません: $f"
        exit 1
    }
}

Write-Host "Pandoc ビルドを開始します..." -ForegroundColor Cyan

$pandocArgs = @()
$pandocArgs += $srcFiles
$pandocArgs += "--from=markdown+east_asian_line_breaks+table_captions"
$pandocArgs += "--to=docx"
$pandocArgs += "--output=$OutputFile"
$pandocArgs += "--reference-doc=templates\ipsj_sig.docx"

# 重要: pandoc-crossref は citeproc よりも前に配置すること
$crossref = Get-Command pandoc-crossref -ErrorAction SilentlyContinue
if ($crossref) {
    $pandocArgs += "--filter=pandoc-crossref"
    $pandocArgs += "-M"
    $pandocArgs += "crossrefYaml=config\crossref_config.yaml"
    $pandocArgs += "-M"
    $pandocArgs += "autoEqnLabels=true"
    $pandocArgs += "-M"
    $pandocArgs += "codeBlockCaptions=true"
} else {
    Write-Warning "pandoc-crossref フィルタが見つからないため、標準機能のみでビルドします。"
}

$pandocArgs += "--citeproc"
$pandocArgs += "--bibliography=bib\references.bib"
$pandocArgs += "--csl=bib\ipsj.csl"

$PSNativeCommandUseErrorActionPreference = $false
& pandoc @pandocArgs

if (Test-Path $OutputFile) {
    # IPSJ 2段組レイアウト用のセクション分割後処理
    if (Get-Command uv -ErrorAction SilentlyContinue) {
        uv run python scripts/postprocess_docx.py $OutputFile
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        python scripts/postprocess_docx.py $OutputFile
    }
    Write-Host "`nビルド成功！ 成果物: $OutputFile" -ForegroundColor Green
} else {
    Write-Error "ビルドに失敗しました。"
    exit 1
}
