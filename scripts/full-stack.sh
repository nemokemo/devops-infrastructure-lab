#!/usr/bin/env bash
set -euo pipefail
mkdir -p artifacts
exec > >(tee artifacts/integration.txt) 2>&1
api=http://127.0.0.1:8000
prom=http://127.0.0.1:9090
stamp() { date -u +%FT%TZ; }
status() { curl --max-time 8 -s -o /dev/null -w '%{http_code}' "$1"; }
echo "$(stamp) check ready and persist real DB event"
[ "$(status "$api/ready")" = 200 ]
curl --fail -sS -H 'Content-Type: application/json' -d '{"name":"CI verification"}' "$api/events"
curl --fail -sS "$api/events" | python -c 'import json,sys; assert any(x["name"]=="CI verification" for x in json.load(sys.stdin))'
for _ in {1..5}; do curl --fail -sS "$api/health" >/dev/null; sleep 6; done
curl --fail -sS "$prom/api/v1/targets" | python -c 'import json,sys; d=json.load(sys.stdin); assert any(t["labels"].get("job")=="api" and t["health"]=="up" for t in d["data"]["activeTargets"])'
curl --fail -sSG "$prom/api/v1/query" --data-urlencode 'query=sum(rate(lab_http_requests_total[1m]))' | python -c 'import json,sys; r=json.load(sys.stdin)["data"]["result"]; assert r and float(r[0]["value"][1])>0'
echo "$(stamp) monitoring verified, inject DB-only outage"
docker compose stop db
[ "$(status "$api/health")" = 200 ]
[ "$(status "$api/ready")" = 503 ]
[ "$(status "$api/events")" = 503 ]
docker compose start db
for _ in {1..30}; do [ "$(status "$api/ready" || true)" = 200 ] && break; sleep 2; done
[ "$(status "$api/ready")" = 200 ]
curl --fail -sS "$api/events" | python -c 'import json,sys; assert any(x["name"]=="CI verification" for x in json.load(sys.stdin))'
echo "$(stamp) service recovered, data retained"
echo "$(stamp) backup, restore in separate DB and compare"
docker compose exec -T db pg_dump -U lab -d lab -Fc -f /tmp/lab.dump
docker compose exec -T db createdb -U lab lab_restore
docker compose exec -T db pg_restore -U lab -d lab_restore /tmp/lab.dump
before=$(docker compose exec -T db psql -U lab -d lab -Atc 'SELECT id,name FROM events ORDER BY id')
after=$(docker compose exec -T db psql -U lab -d lab_restore -Atc 'SELECT id,name FROM events ORDER BY id')
[ -n "$before" ]; [ "$before" = "$after" ]
echo "$(stamp) restore matched rows in separate lab_restore database"
