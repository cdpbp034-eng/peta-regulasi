# Menarik sumber yang menolak server GitHub (peraturan.go.id, ifsb.org, KNEKS) dari komputer ini, lalu push ke repo.
# Dijalankan Task Scheduler. Folder ini khusus untuk robot: perubahan manual di dalamnya akan ditimpa.
Set-Location (Split-Path $PSScriptRoot)
Start-Transcript -Path "lokal\log.txt" -Force | Out-Null
$env:PYTHONIOENCODING = "utf-8"
# IFSB menolak skrip (403) bahkan dari jaringan lokal: diperbarui manual lewat browser.
$src = "LPS,BAZNAS,BWI,BPJPH,Kemenag,Kemenkeu,KNEKS"
$stamp = "lokal\.full-terakhir"
$mode = "quick"
if (!(Test-Path $stamp) -or ((Get-Date) - (Get-Item $stamp).LastWriteTime).TotalDays -ge 7) { $mode = "full" }
# Tanpa versi kunci: Python di komputer ini bisa lebih baru dari yang dipakai server.
if (!(Test-Path ".venv")) { py -3 -m venv .venv; .venv\Scripts\python -m pip install -q requests beautifulsoup4 lxml }
$ok = $false
for ($i = 1; $i -le 3 -and -not $ok; $i++) {
    # Mulai dari versi terbaru di GitHub agar tidak bentrok dengan robot per jam di server.
    git fetch -q origin main; git reset -q --hard origin/main
    .venv\Scripts\python -m scraper.run $mode $src
    git add docs/data
    git diff --cached --quiet
    if ($LASTEXITCODE -eq 0) { $ok = $true; break }
    git commit -q -m "Data regulasi dari komputer lokal $(Get-Date -Format s)"
    git push -q origin main
    $ok = ($LASTEXITCODE -eq 0)
}
if ($ok -and $mode -eq "full") { New-Item -ItemType File -Force $stamp | Out-Null }
Stop-Transcript | Out-Null
