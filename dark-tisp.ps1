# DARK-TISP launcher. Works from any folder.
#   dark-tisp start [port]   start the server in the background (this PC only)
#   dark-tisp stop           stop the background server
#   dark-tisp status         show server state and configuration
#   dark-tisp open           open the dashboard in the browser
#   dark-tisp logs           show the last log lines
#   dark-tisp <other>        passed to the DARK-TISP CLI (seed, keygen, version, run)

$Root    = $PSScriptRoot
$Python  = Join-Path $Root '.venv\Scripts\python.exe'
$RunDir  = Join-Path $Root 'run'
$Log     = Join-Path $RunDir 'server.log'
$State   = Join-Path $RunDir 'server.json'
$Command = if ($args.Count) { [string]$args[0] } else { 'help' }

if (-not (Test-Path $Python)) {
    Write-Host "Virtual environment missing: $Python. Follow the install steps in README.md."
    exit 1
}
# .env and the SQLite path are relative to the project folder.
Set-Location $Root

# Returns the saved server only if that process is still ours (PIDs get reused).
function Get-TispServer {
    if (-not (Test-Path $State)) { return $null }
    $s = Get-Content $State -Raw | ConvertFrom-Json
    $p = Get-CimInstance Win32_Process -Filter "ProcessId=$($s.pid)" -ErrorAction SilentlyContinue
    if ($p -and $p.CommandLine -like '*dark_tisp.cli*') { return $s }
    return $null
}

function Test-TispHealth([int]$Port) {
    try {
        $r = Invoke-RestMethod "http://127.0.0.1:$Port/healthz" -TimeoutSec 2
        return ($r.service -eq 'dark-tisp')
    } catch { return $false }
}

switch ($Command) {
    'start' {
        $port = 8080
        if ($args.Count -gt 1) { $port = [int]$args[1] }
        $s = Get-TispServer
        if ($s) { Write-Host "Already running: http://localhost:$($s.port)/ui"; exit 0 }
        if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
            Write-Host "Port $port is in use by another program. Try: dark-tisp start 8090"
            exit 1
        }
        New-Item -ItemType Directory -Force $RunDir | Out-Null
        # Created through WMI so the server does not belong to, or die with, this terminal.
        $cmd  = "cmd.exe /d /s /c `"`"$Python`" -m dark_tisp.cli run --host 127.0.0.1 --port $port > `"$Log`" 2>&1`""
        $si   = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }
        $r    = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
                    CommandLine = $cmd; CurrentDirectory = $Root; ProcessStartupInformation = $si }
        if ($r.ReturnValue -ne 0) { Write-Host "Could not start the server (code $($r.ReturnValue))."; exit 1 }
        @{ pid = $r.ProcessId; port = $port } | ConvertTo-Json | Out-File $State -Encoding ascii
        for ($i = 0; $i -lt 30; $i++) {
            if (Test-TispHealth $port) { Write-Host "DARK-TISP is running: http://localhost:$port/ui"; exit 0 }
            if (-not (Get-TispServer)) { break }
            Start-Sleep -Seconds 1
        }
        Write-Host "The server did not become healthy. Last log lines:"
        Get-Content $Log -Tail 15 -ErrorAction SilentlyContinue
        exit 1
    }
    'stop' {
        $s = Get-TispServer
        if (-not $s) { Write-Host 'DARK-TISP is not running in the background.'; exit 0 }
        & taskkill.exe /PID $s.pid /T /F | Out-Null
        Remove-Item $State -Force
        Write-Host 'DARK-TISP stopped.'
    }
    'status' {
        $s = Get-TispServer
        if ($s -and (Test-TispHealth $s.port)) { Write-Host "Server:              running at http://localhost:$($s.port)/ui" }
        elseif ($s) { Write-Host "Server:              started on port $($s.port) but not responding (see: dark-tisp logs)" }
        else { Write-Host 'Server:              stopped' }
        & $Python -m dark_tisp.cli status
        exit $LASTEXITCODE
    }
    'open' {
        $s = Get-TispServer
        if (-not $s) { Write-Host 'Not running. Start it first: dark-tisp start'; exit 1 }
        Start-Process "http://localhost:$($s.port)/ui"
    }
    'logs' {
        if (Test-Path $Log) { Get-Content $Log -Tail 40 } else { Write-Host 'No log yet.' }
    }
    { $_ -in 'help', '-h', '--help' } {
        Get-Content $PSCommandPath -TotalCount 7 | ForEach-Object { $_ -replace '^# ?', '' }
    }
    default {
        & $Python -m dark_tisp.cli @args
        exit $LASTEXITCODE
    }
}
