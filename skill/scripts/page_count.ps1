# Count the pages of a DOCX, and optionally export it to PDF, using Word itself.
#
# Why a script file: the equivalent one-liner is full of $ sigils and nested
# quotes, and it breaks differently in every shell.  A harness that had to
# retype it kept hitting quoting errors and gave up without checking the page
# limit.  Call this instead.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File skill/scripts/page_count.ps1 `
#       -Docx <absolute path to report.docx> [-Pdf <absolute path to report.pdf>]
#
# Prints one line: the page count.  Exits non-zero if Word is unavailable.
#
# Do NOT count pages by opening the DOCX with a PDF reader (pymupdf and the
# like).  A DOCX does not store page breaks, so the number is wrong.
param(
    [Parameter(Mandatory = $true)][string]$Docx,
    [string]$Pdf
)
$ErrorActionPreference = 'Stop'

if (-not [System.IO.Path]::IsPathRooted($Docx)) {
    $Docx = (Resolve-Path -LiteralPath $Docx).Path
}
if (-not (Test-Path -LiteralPath $Docx)) { throw "not found: $Docx" }

$word = New-Object -ComObject Word.Application
$word.Visible = $false
try {
    $doc = $word.Documents.Open($Docx, $false, $true)
    try {
        $doc.Repaginate()
        # 2 = wdStatisticPages
        $pages = $doc.ComputeStatistics(2)
        if ($Pdf) {
            if (-not [System.IO.Path]::IsPathRooted($Pdf)) {
                $Pdf = Join-Path (Get-Location).Path $Pdf
            }
            # 17 = wdExportFormatPDF
            $doc.ExportAsFixedFormat($Pdf, 17)
        }
        Write-Output $pages
    } finally { $doc.Close($false) }
} finally { $word.Quit() }
