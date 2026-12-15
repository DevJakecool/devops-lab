#!/usr/bin/env bash
set -euo pipefail

echo "== 1. containers =="
docker compose ps

echo
echo "== 2. redes docker =="
docker network ls --filter name=devops-lab

echo
echo "== 3. DNS embutido do compose (nome do servico -> IP) =="
docker compose exec -T tools dig +short api
docker compose exec -T tools dig +short redis

echo
echo "== 4. HTTP de dentro da rede (sem passar pelo host) =="
docker compose exec -T tools curl -s -o /dev/null \
  -w "api:8000  -> %{http_code} em %{time_total}s\n" http://api:8000/health
docker compose exec -T tools curl -s -o /dev/null \
  -w "proxy:80  -> %{http_code} em %{time_total}s\n" http://proxy/health

echo
echo "== 5. Rotas do container (gateway da rede bridge) =="
docker compose exec -T tools ip route

echo
echo "== 6. Portas publicadas no host =="
docker compose ps --format 'table {{.Name}}\t{{.Ports}}'

echo
echo "== 7. Ultimas linhas do worker =="
docker compose logs --tail=10 worker