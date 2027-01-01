# Three identical runs against whatever code is in the current folder.
param([Parameter(Mandatory)][string]$Label, [Parameter(Mandatory)][string]$Out)

$compose = "-p", "seatrush", "-f", "docker-compose.yml", "-f", "docker-compose.load.yml"
docker compose @compose up -d --build --wait
if ($LASTEXITCODE -ne 0) { throw "Could not start the app" }

foreach ($run in 1..3) {
    docker compose @compose exec redis redis-cli -n 1 flushdb
    docker compose @compose exec api python -m loadtest.prepare --users 1000
    if ($LASTEXITCODE -ne 0) { throw "Could not prepare the load database" }
    locust -f backend/loadtest/locustfile.py --host http://localhost:8001 --headless `
        -u 1000 -r 50 -t 2m --only-summary --csv "$Out/$Label-run$run"
    docker compose @compose exec api python -m loadtest.check | Tee-Object "$Out/$Label-run${run}_check.txt"
    Start-Sleep -Seconds 30
}