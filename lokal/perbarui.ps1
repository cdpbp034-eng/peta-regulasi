# Menarik sumber yang menolak server GitHub (peraturan.go.id dan KNEKS) dari komputer ini, lalu push ke repo.
# Dijalankan Task Scheduler. Folder ini khusus untuk robot: perubahan manual di dalamnya akan ditimpa.
Set-Location (Split-Path $PSScriptRoot)
Start-Transcript -Path "lokal\log.txt" -Force | Out-Null
$env:PYTHONIOENCODING = "utf-8"
# IFSB menolak skrip (403) bahkan dari jaringan lokal: diperbarui manual lewat browser.
$src = "LPS,BAZNAS,BWI,BPJPH,Kemenag,Kemenkeu,KNEKS"
$stamp = "lokal\.full-terakhir"
$tmp = Join-Path $env:TEMP "peta-regulasi-hasil"
$mode = "quick"
if (!(Test-Path $stamp) -or ((Get-Date) - (Get-Item $stamp).LastWriteTime).TotalDays -ge 7) { $mode = "full" }
# Tanpa versi kunci: Python di komputer ini bisa lebih baru dari yang dipakai server.
if (!(Test-Path ".venv")) { py -3 -m venv .venv; .venv\Scripts\python -m pip install -q requests beautifulsoup4 lxml }
git fetch -q origin main; git reset -q --hard origin/main
.venv\Scripts\python -m scraper.run $mode $src
# Simpan hasil di luar repo, supaya bisa digabung ke versi GitHub terbaru tanpa menarik ulang.
New-Item -ItemType Directory -Force $tmp | Out-Null
Copy-Item docs\data\regulasi.json, docs\data\meta.json, docs\data\ringkasan.json $tmp -Force -ErrorAction SilentlyContinue
$ok = $false
for ($i = 1; $i -le 5 -and -not $ok; $i++) {
    git fetch -q origin main; git reset -q --hard origin/main
    .venv\Scripts\python -m scraper.run graft $tmp $src
    git add docs/data
    git commit -q -m "Data regulasi dari komputer lokal $(Get-Date -Format s)"
    git push -q origin main
    $ok = ($LASTEXITCODE -eq 0)
    if (-not $ok) { Start-Sleep -Seconds 20 }
}
if ($ok -and $mode -eq "full") { New-Item -ItemType File -Force $stamp | Out-Null }
Stop-Transcript | Out-Null
