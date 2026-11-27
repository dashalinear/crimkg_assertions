# Update the table of contents of build/thesis.docx in Microsoft Word and save the PDF.
#
#   .\scripts\render_pdf.ps1 -Step toc   update the table of contents, save, write build/toc.txt
#   .\scripts\render_pdf.ps1 -Step pdf   open the document read-only and save build/thesis.pdf
#
# Run the two steps one after the other from an interactive PowerShell session, as two
# separate commands. On this computer the PDF export hung when it ran in the same Word
# process as the update of the table of contents, or when started from a non-interactive
# shell; the plain sequence below is the one that works.

param([Parameter(Mandatory = $true)][ValidateSet("toc", "pdf")][string]$Step)

$root = Split-Path -Parent $PSScriptRoot
$docx = Join-Path $root "build\thesis.docx"
$pdf = Join-Path $root "build\thesis.pdf"
$toc = Join-Path $root "build\toc.txt"

if ($Step -eq "toc") {
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0
    try {
        # Open(FileName, ConfirmConversions, ReadOnly, AddToRecentFiles)
        $doc = $word.Documents.Open($docx, $false, $false, $false)
        foreach ($t in $doc.TablesOfContents) { $t.Update() }
        $doc.TablesOfContents.Item(1).Range.Text | Out-File -FilePath $toc -Encoding utf8
        $doc.Save()
        $doc.Close($false)
        "table of contents updated"
    }
    finally { $word.Quit() }
}

if ($Step -eq "pdf") {
    if (Test-Path $pdf) { Remove-Item $pdf -Force }
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0
    try {
        $doc = $word.Documents.Open($docx, $false, $true, $false)
        # SaveAs2(FileName, FileFormat = 17 (wdFormatPDF))
        $doc.SaveAs2($pdf, 17)
        $doc.Close($false)
        "pdf saved"
    }
    finally { $word.Quit() }
}
