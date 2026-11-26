# CrimKG-RU: offline snapshot of a stopped Neo4j Desktop database into an
# isolated, auth-disabled, localhost-only read instance.
# - Reads the source store only through `neo4j-admin database dump` (offline).
# - Never starts, stops, or reconfigures the original DBMS.
# - The isolated copy lives under <Root>\<RunId> (default Root: %LOCALAPPDATA%\CrimKG_IsolatedDB).
#
# Example (paths depend on the local Neo4j Desktop installation):
#   .\scripts\db_snapshot.ps1 -RunId 20261103_213402_87f131 -Step All `
#       -DbmsHome "$env:USERPROFILE\.Neo4jDesktop2\Data\dbmss\<dbms-id>" `
#       -JavaHome "$env:USERPROFILE\.Neo4jDesktop2\Cache\runtime\<jdk-folder>"
param(
    [Parameter(Mandatory = $true)][string]$RunId,
    [string]$Database = 'casesv42test',
    [string]$DbmsHome = '',
    [string]$JavaHome = '',
    [string]$Root = (Join-Path $env:LOCALAPPDATA 'CrimKG_IsolatedDB'),
    [int]$BoltPort = 17687,
    [int]$HttpPort = 17474,
    [ValidateSet('Dump', 'Load', 'Check', 'Start', 'Stop', 'All')][string]$Step = 'All'
)
$ErrorActionPreference = 'Stop'
$root = Join-Path $Root $RunId
$dumpDir = Join-Path $root 'dump'
$isoHome = Join-Path $root 'home'
$report = Join-Path $root 'snapshot_report.json'

if (($Step -in @('Dump', 'Load', 'All')) -and (-not $DbmsHome)) { throw '-DbmsHome is required for Dump and Load.' }
if (($Step -ne 'Stop') -and (-not $JavaHome)) { throw '-JavaHome is required.' }

New-Item -ItemType Directory -Force -Path $root, $dumpDir | Out-Null

function Write-Report([hashtable]$patch) {
    $cur = @{}
    if (Test-Path $report) {
        (Get-Content $report -Raw -Encoding UTF8 | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $cur[$_.Name] = $_.Value }
    }
    foreach ($k in $patch.Keys) { $cur[$k] = $patch[$k] }
    $tmp = "$report.tmp"
    $cur | ConvertTo-Json -Depth 6 | Set-Content -Path $tmp -Encoding UTF8
    Move-Item -Force $tmp $report
}

function Invoke-Native([string]$exe, [string[]]$argv, [string]$logName) {
    $log = Join-Path $root $logName
    $p = Start-Process -FilePath $exe -ArgumentList $argv -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err"
    return $p.ExitCode
}

if ($JavaHome) { $env:JAVA_HOME = $JavaHome }
$env:NEO4J_ACCEPT_LICENSE_AGREEMENT = 'yes'

if ($Step -in 'Dump', 'All') {
    $listening = Get-NetTCPConnection -LocalPort 7687 -State Listen -ErrorAction SilentlyContinue
    if ($listening) { throw 'Original DBMS appears to be running on 7687; offline dump requires it stopped.' }
    $env:NEO4J_HOME = $DbmsHome
    $env:NEO4J_CONF = Join-Path $DbmsHome 'conf'
    $admin = Join-Path $DbmsHome 'bin\neo4j-admin.bat'
    $code = Invoke-Native $admin @('database', 'dump', $Database, "--to-path=$dumpDir") 'dump'
    $dumpFile = Join-Path $dumpDir "$Database.dump"
    if ($code -ne 0 -or -not (Test-Path $dumpFile)) {
        Write-Report @{ dump_status = 'FAILED'; dump_exit_code = $code }
        throw "neo4j-admin dump failed with exit code $code"
    }
    $h = (Get-FileHash $dumpFile -Algorithm SHA256).Hash
    Set-Content -Path "$dumpFile.sha256" -Value "$h  $Database.dump" -Encoding ASCII
    Write-Report @{ database = $Database; dump_status = 'CREATED'; dump_exit_code = $code;
        dump_bytes = (Get-Item $dumpFile).Length; dump_sha256 = $h;
        dump_created_at = (Get-Date).ToUniversalTime().ToString('o'); original_dbms_modified = $false }
}

if ($Step -in 'Load', 'All') {
    # Isolated NEO4J_HOME: copy of the DBMS distribution without its data, with a minimal conf.
    if (-not (Test-Path (Join-Path $isoHome 'conf\neo4j.conf'))) {
        if (Test-Path $isoHome) { Remove-Item -Recurse -Force $isoHome }
        New-Item -ItemType Directory -Force -Path $isoHome | Out-Null
        foreach ($d in 'bin', 'lib') { Copy-Item -Recurse (Join-Path $DbmsHome $d) (Join-Path $isoHome $d) }
        New-Item -ItemType Directory -Force -Path (Join-Path $isoHome 'conf'), (Join-Path $isoHome 'data'), (Join-Path $isoHome 'logs'), (Join-Path $isoHome 'plugins'), (Join-Path $isoHome 'run'), (Join-Path $isoHome 'import') | Out-Null
        $conf = @"
initial.dbms.default_database=$Database
dbms.security.auth_enabled=false
server.default_listen_address=127.0.0.1
server.bolt.enabled=true
server.bolt.listen_address=127.0.0.1:$BoltPort
server.http.enabled=true
server.http.listen_address=127.0.0.1:$HttpPort
server.https.enabled=false
server.cluster.listen_address=127.0.0.1:16000
server.cluster.raft.listen_address=127.0.0.1:17000
server.routing.listen_address=127.0.0.1:17688
server.backup.enabled=false
server.memory.heap.initial_size=1g
server.memory.heap.max_size=2g
server.memory.pagecache.size=2g
dbms.usage_report.enabled=false
db.transaction.timeout=120s
"@
        Set-Content -Path (Join-Path $isoHome 'conf\neo4j.conf') -Value $conf -Encoding ASCII
    }
    $env:NEO4J_HOME = $isoHome
    $env:NEO4J_CONF = Join-Path $isoHome 'conf'
    $admin = Join-Path $isoHome 'bin\neo4j-admin.bat'
    $code = Invoke-Native $admin @('database', 'load', $Database, "--from-path=$dumpDir", '--overwrite-destination=true') 'load'
    Write-Report @{ load_exit_code = $code; load_status = $(if ($code -eq 0) { 'PASSED' } else { 'FAILED' }) }
    if ($code -ne 0) { throw "neo4j-admin load failed with exit code $code" }
}

if ($Step -in 'Check', 'All') {
    $env:NEO4J_HOME = $isoHome
    $env:NEO4J_CONF = Join-Path $isoHome 'conf'
    $admin = Join-Path $isoHome 'bin\neo4j-admin.bat'
    $rep = Join-Path $root 'consistency'
    New-Item -ItemType Directory -Force -Path $rep | Out-Null
    $code = Invoke-Native $admin @('database', 'check', $Database, "--report-path=$rep", '--max-off-heap-memory=2G', '--threads=2') 'check'
    Write-Report @{ consistency_exit_code = $code; consistency_status = $(if ($code -eq 0) { 'PASSED' } else { 'FAILED_SEE_REPORT' }) }
}

if ($Step -in 'Start', 'All') {
    $env:NEO4J_HOME = $isoHome
    $env:NEO4J_CONF = Join-Path $isoHome 'conf'
    $neo = Join-Path $isoHome 'bin\neo4j.bat'
    $p = Start-Process -FilePath $neo -ArgumentList @('console') -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $root 'server.out') -RedirectStandardError (Join-Path $root 'server.err')
    $deadline = (Get-Date).AddMinutes(4)
    while ((Get-Date) -lt $deadline) {
        if (Get-NetTCPConnection -LocalPort $BoltPort -State Listen -ErrorAction SilentlyContinue) { break }
        Start-Sleep -Seconds 3
    }
    $up = [bool](Get-NetTCPConnection -LocalPort $BoltPort -State Listen -ErrorAction SilentlyContinue)
    Write-Report @{ isolated_server_pid = $p.Id; isolated_bolt = "bolt://127.0.0.1:$BoltPort"; isolated_server_up = $up }
    if (-not $up) { throw 'Isolated server did not open bolt port in time.' }
}

if ($Step -eq 'Stop') {
    $conn = Get-NetTCPConnection -LocalPort $BoltPort -State Listen -ErrorAction SilentlyContinue
    if ($conn) {
        $owner = Get-CimInstance Win32_Process -Filter "ProcessId=$($conn.OwningProcess)"
        if ($owner.CommandLine -notlike "*$isoHome*") { throw 'Port owner is not this isolated instance; refusing to stop.' }
        Stop-Process -Id $conn.OwningProcess
    }
    Write-Report @{ isolated_server_up = $false }
}
Get-Content $report -Raw -Encoding UTF8
