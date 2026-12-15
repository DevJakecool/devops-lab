"""API de status: expõe o resultado das checagens gravadas pelo worker."""
from __future__ import annotations

import json
import os
import socket
import time
from datetime import datetime, timezone

import redis
from fastapi import FastAPI, HTTPException

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))

app = FastAPI(title="devops-lab status api", version="0.1.0")

# Conexão é criada de forma preguiçosa pelo redis-py; não quebra o import se o Redis cair.
db = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)


@app.get("/health")
def health() -> dict:
    """Liveness: de propósito NÃO toca no Redis. Responde se o processo está vivo."""
    return {
        "status": "ok",
        "service": "api",
        "now": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }

# Doing stuff here, do not touch the Redis connection until we need it, so that the health check can succeed even if Redis is down.
@app.get("/status")
def status() -> dict:
    """Readiness: depende do Redis. Se o Redis falhar, devolve 503."""
    try:
        targets = sorted(db.smembers("targets"))
        checks = []
        for target in targets:
            raw = db.get(f"check:{target}")
            if raw is not None:
                checks.append(json.loads(raw))
        return {"last_run": db.get("last_run"), "checks": checks}
    except redis.RedisError as exc:
        raise HTTPException(status_code=503, detail=f"redis indisponivel: {exc}") from exc


@app.get("/diagnostico")
def diagnostico() -> dict:
    """Faz DNS + TCP na mão para você ver o que o cliente Redis faz por baixo."""
    infos = socket.getaddrinfo(REDIS_HOST, REDIS_PORT, type=socket.SOCK_STREAM)
    ip = infos[0][4][0]

    start = time.perf_counter()
    try:
        with socket.create_connection((ip, REDIS_PORT), timeout=2):
            tcp_ok = True
            connect_ms = round((time.perf_counter() - start) * 1000, 1)
    except OSError:
        tcp_ok = False
        connect_ms = None

    return {
        "host": REDIS_HOST,
        "resolved_ip": ip,
        "tcp_connect_ok": tcp_ok,
        "connect_ms": connect_ms,
    }