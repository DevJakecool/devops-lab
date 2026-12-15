"""Worker: checa alvos HTTP a cada N segundos e grava o resultado no Redis."""
from __future__ import annotations

import json
import os
import signal
import time
from datetime import datetime, timezone

import httpx
import redis

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
INTERVAL = int(os.getenv("CHECK_INTERVAL_SECONDS", "10"))
TIMEOUT = float(os.getenv("CHECK_TIMEOUT_SECONDS", "2"))
TARGETS = [t.strip() for t in os.getenv("TARGETS", "").split(",") if t.strip()]

_keep_running = True


def _stop(signum: int, _frame) -> None:
    """Handler de sinal: pede parada graciosa em vez de morrer no meio do ciclo."""
    global _keep_running
    print(f"[worker] sinal {signum} recebido, parando apos o ciclo atual", flush=True)
    _keep_running = False


signal.signal(signal.SIGTERM, _stop)
signal.signal(signal.SIGINT, _stop)


def check_once(client: httpx.Client, target: str) -> dict:
    start = time.perf_counter()
    try:
        response = client.get(target, timeout=TIMEOUT)
        # 4xx significa "serviço vivo, requisição errada". 5xx significa "quebrado".
        ok, code, error = response.status_code < 500, response.status_code, None
    except httpx.HTTPError as exc:
        ok, code, error = False, None, f"{type(exc).__name__}: {exc}"

    return {
        "target": target,
        "ok": ok,
        "status_code": code,
        "latency_ms": round((time.perf_counter() - start) * 1000, 1),
        "error": error,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def main() -> None:
    print(f"[worker] alvos={TARGETS} intervalo={INTERVAL}s redis={REDIS_HOST}:{REDIS_PORT}", flush=True)
    store = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

    with httpx.Client() as client:
        while _keep_running:
            pipe = store.pipeline()
            for target in TARGETS:
                result = check_once(client, target)
                print(f"[worker] {result['target']} ok={result['ok']} {result['latency_ms']}ms", flush=True)
                pipe.set(f"check:{target}", json.dumps(result))
                pipe.sadd("targets", target)
            pipe.set("last_run", datetime.now(timezone.utc).isoformat(timespec="seconds"))
            pipe.execute()

            # Dormir em fatias de 100ms para reagir rápido ao SIGTERM.
            for _ in range(INTERVAL * 10):
                if not _keep_running:
                    break
                time.sleep(0.1)

    print("[worker] encerrado de forma limpa", flush=True)


if __name__ == "__main__":
    main()