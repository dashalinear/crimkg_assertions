# Update the table of contents of build/thesis.docx in Microsoft Word, save the document,
# write build/toc.txt (the updated table of contents: heading and page number per line) and
# export build/thesis.pdf. Progress is logged to build/render.log.
#
# Usage: powershell -ExecutionPolicy Bypass -File scripts/render_pdf.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$docx = Join-Path $root "build\thesis.docx"
$pdf = Join-Path $root "build\thesis.pdf"
$toc = Join-Path $root "build\toc.txt"
$log = Join-Path $root "build\render.log"

function Write-Step($text) { "$(Get-Date -Format HH:mm:ss) $text" | Out-File -FilePath $log -Append -Encoding utf8 }

"" | Out-File -FilePath $log -Encoding utf8
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
$word.Options.CheckSpellingAsYouType = $false
$word.Options.CheckGrammarAsYouType = $false
try {
    Write-Step "open"
    # Open(FileName, ConfirmConversions, ReadOnly, AddToRecentFiles)
    $doc = $word.Documents.Open($docx, $false, $false, $false)
    $doc.ShowSpellingErrors = $false
    $doc.ShowGrammaticalErrors = $false
    Write-Step "update table of contents"
    foreach ($t in $doc.TablesOfContents) { $t.Update() }
    Write-Step "save"
    $doc.Save()
    Write-Step "read table of contents"
    $doc.TablesOfContents.Item(1).Range.Text | Out-File -FilePath $toc -Encoding utf8
    Write-Step "export pdf"
    # SaveAs2(FileName, FileFormat = 17 (wdFormatPDF)); ExportAsFixedFormat did not finish
    # on this computer
    $doc.SaveAs2($pdf, 17)
    Write-Step "close"
    $doc.Close($false)
    Write-Step "done"
}
finally {
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}
