# build_sample.ps1 - sample_src 専用 Pandoc ビルドスクリプト
$ErrorActionPreference = "Stop"

# リポジトリルートへカレントディレクトリを移動
$RepoRoot = Resolve-Path "$PSScriptRoot\..\.."
Set-Location $RepoRoot

$OutputDir = "dist"
$OutputFile = "$OutputDir\sample_draft.docx"

if (-not (Test-Path $OutputDir)) {
    New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null
}

if (Test-Path "$env:LOCALAPPDATA\Pandoc\pandoc.exe") {
    $env:Path = "$env:LOCALAPPDATA\Pandoc;" + $env:Path
}

$sampleFiles = @(
    "sample_src\00_abstract.md",
    "sample_src\01_introduction.md",
    "sample_src\02_related_work.md",
    "sample_src\03_proposed_method.md",
    "sample_src\04_implementation.md",
    "sample_src\05_evaluation.md",
    "sample_src\06_conclusion.md",
    "sample_src\07_acknowledgements.md",
    "sample_src\08_appendix.md"
)

foreach ($f in $sampleFiles) {
    if (-not (Test-Path $f)) {
        Write-Error "サンプル原稿ファイルが見つかりません: $f"
        exit 1
    }
}

Write-Host "sample_src の Pandoc ビルドを開始します..." -ForegroundColor Cyan

$pandocArgs = @()
$pandocArgs += $sampleFiles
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

& pandoc @pandocArgs

if ($LASTEXITCODE -eq 0 -and (Test-Path $OutputFile)) {
    Write-Host "`nサンプル原稿のビルド成功！ 成果物: $OutputFile" -ForegroundColor Green
} else {
    Write-Error "ビルドに失敗しました。"
    exit 1
}
