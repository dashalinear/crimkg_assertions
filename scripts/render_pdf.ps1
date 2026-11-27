# Update the table of contents and fields of build/thesis.docx in Microsoft Word, save the
# document, export build/thesis.pdf and write build/pages.json with the page of every
# first-level heading (used to check the volume of the main text).
#
# Usage: powershell -ExecutionPolicy Bypass -File scripts/render_pdf.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$docx = Join-Path $root "build\thesis.docx"
$pdf = Join-Path $root "build\thesis.pdf"
$pages = Join-Path $root "build\pages.json"

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($docx, $false, $false, $false)
    $doc.Fields.Update() | Out-Null
    foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
    $doc.Repaginate()
    foreach ($toc in $doc.TablesOfContents) { $toc.UpdatePageNumbers() }
    $headings = @()
    foreach ($p in $doc.Paragraphs) {
        $style = $p.Style.NameLocal
        if ($style -eq "Heading 1" -or $style -eq "Заголовок 1") {
            $headings += [pscustomobject]@{
                text = $p.Range.Text.Trim()
                page = $p.Range.Information(3)
            }
        }
    }
    $total = $doc.ComputeStatistics(2)
    $doc.Save()
    $doc.ExportAsFixedFormat($pdf, 17)
    $doc.Close($false)
    [pscustomobject]@{ total_pages = $total; headings = $headings } |
        ConvertTo-Json -Depth 4 | Out-File -FilePath $pages -Encoding utf8
    Write-Output "pages: $total"
}
finally {
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}
