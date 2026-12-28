# Opens the workbook in WPS Spreadsheets (or Excel), recalculates, saves, optionally writes a PDF of all sheets,
# and closes only what it started: programs without a window that were not there before.
param([Parameter(Mandatory)][string]$Path, [string]$Pdf)
$ErrorActionPreference = 'Stop'
$names = 'et', 'excel', 'wps', 'wpscloudsvr'
$before = @(Get-Process $names -ErrorAction SilentlyContinue | ForEach-Object Id)
if (Get-Process et, excel, wps -ErrorAction SilentlyContinue) { throw "Close WPS / Excel first; this script does not touch windows you have open." }
$app = $null
foreach ($id in 'Ket.Application', 'Excel.Application') { try { $app = New-Object -ComObject $id; break } catch { } }
if (-not $app) { throw "Neither WPS nor Excel is installed." }
Get-Process et, excel -ErrorAction SilentlyContinue | Where-Object { $_.Id -notin $before } | ForEach-Object { try { $_.PriorityClass = 'BelowNormal' } catch { } }
try {
    $app.Visible = $false; $app.DisplayAlerts = $false
    $book = $app.Workbooks.Open((Resolve-Path $Path).Path)
    $app.CalculateFull(); $book.Save()
    if ($Pdf) { $book.ExportAsFixedFormat(0, $Pdf) }
    $book.Close($false)
    "$($app.Name) $($app.Version)"
} finally {
    $app.Quit(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($app)
    foreach ($i in 1..3) {                                       # the cloud service of WPS starts itself once more after the first stop
        Start-Sleep 2
        Get-Process $names -ErrorAction SilentlyContinue | Where-Object { $_.Id -notin $before -and $_.MainWindowHandle -eq 0 } |
            Stop-Process -Force -Confirm:$false -ErrorAction SilentlyContinue
    }
}
exit 0
