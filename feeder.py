#!/usr/bin/env python3
"""WorkBuddy2API-Hub X-Device-Token Docker sidecar feeder (wine64 + Windows node.exe).

Generates a real CN WorkBuddy v3:... X-Device-Token via the user's locally supplied
official native/turing-sdk under headless wine64, and pushes it to WorkBuddy2API-Hub
over the internal Docker network (and optionally writes it atomically to a file).

Security: never prints token contents or API keys to stdout/stderr.
"""

import glob
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

GATEWAY_URL = os.environ.get("GATEWAY_URL", "http://WorkBuddy2API-Hub:8788").rstrip("/")
ENV_API_KEY = os.environ.get("WB_API_KEY", "").strip()
PUSH_MODE = os.environ.get("PUSH_MODE", "both").strip().lower()
INTERVAL_SECONDS = max(30, int(os.environ.get("INTERVAL_SECONDS", "180")))
TTL_SECONDS = max(60, int(os.environ.get("TTL_SECONDS", "600")))
WINE_TIMEOUT = max(15, int(os.environ.get("WINE_TIMEOUT_SECONDS", "60")))
ACCOUNTS_DIR = os.environ.get("ACCOUNTS_DIR", "/wb-accounts")
RUNTIME_DIR = os.environ.get("RUNTIME_DIR", "/runtime")
TOKEN_FILE_OUT = os.environ.get("TOKEN_FILE_OUT", "").strip()

TOKEN_TMP = "/tmp/wb-device-token.txt"
WINE_LOG = "/tmp/wine-gen.log"
HEALTH_FILE = "/tmp/feeder-healthy"
MAX_TOKEN_LEN = 131072

_STOP = False


def _handle_signal(signum, _frame):
    global _STOP
    _STOP = True
    log(f"Received signal {signum}, shutting down...")


signal.signal(signal.SIGTERM, _handle_signal)
signal.signal(signal.SIGINT, _handle_signal)


def log(msg: str) -> None:
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def load_api_key() -> str:
    if ENV_API_KEY:
        return ENV_API_KEY
    settings_path = os.path.join(ACCOUNTS_DIR, "settings.json")
    try:
        with open(settings_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        for item in data.get("api_keys") or []:
            if isinstance(item, dict):
                if item.get("enabled") and not item.get("deleted_at") and item.get("key"):
                    return str(item["key"]).strip()
            elif isinstance(item, str) and item.strip():
                return item.strip()
    except Exception as exc:
        log(f"WARN: failed to read api_keys from {settings_path}: {exc}")
    return ""


def discover_cn_workbuddy_uids() -> list[str]:
    uids: list[str] = []
    if not os.path.isdir(ACCOUNTS_DIR):
        return uids
    for fp in sorted(glob.glob(os.path.join(ACCOUNTS_DIR, "*.json"))):
        bn = os.path.basename(fp)
        if bn in ("settings.json", "active_realm.json", "external-api.json", "proxies.json"):
            continue
        try:
            with open(fp, "r", encoding="utf-8") as f:
                d = json.load(f)
            if not isinstance(d, dict):
                continue
            uid = str(d.get("uid") or "").strip()
            domain = str(d.get("domain") or "").strip().lower()
            product = str(d.get("product") or "").strip().lower()
            if uid and domain == "www.codebuddy.cn" and product == "workbuddy" and not d.get("accountBanned"):
                uids.append(uid)
        except Exception:
            continue
    return uids


def is_valid_token(tok: str) -> bool:
    if not tok or len(tok) > MAX_TOKEN_LEN:
        return False
    return all(0x21 <= ord(ch) <= 0x7E for ch in tok)


def write_token_atomic(path: str, token: str) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(token + "\n")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, path)


def cleanup_wine() -> None:
    """Terminate lingering wineserver and Wine helper daemons so PIDs never accumulate."""
    wineserver_bin = shutil.which("wineserver") or "/usr/lib/wine/wineserver"
    if not os.path.exists(wineserver_bin):
        return
    try:
        subprocess.run(
            [wineserver_bin, "-k"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
            check=False,
        )
    except Exception:
        pass


def generate_token() -> str:
    if os.path.exists(TOKEN_TMP):
        try:
            os.remove(TOKEN_TMP)
        except OSError:
            pass

    wine_bin = shutil.which("wine64") or "/usr/lib/wine/wine64"
    cmd = [
        wine_bin,
        f"Z:{RUNTIME_DIR}/node.exe",
        f"Z:{RUNTIME_DIR}/generate.cjs",
        "--client",
        "workbuddy",
        "--sdk",
        f"Z:{RUNTIME_DIR}/turing-sdk",
        "--out",
        f"Z:{TOKEN_TMP}",
        "--timeout-ms",
        "20000",
    ]
    # Redirect stdout/stderr to a file (never PIPE) so wineserver cannot hold pipe FDs open.
    # Run in its own session and always clean up wineserver afterwards so zombie/background
    # Wine daemons never exhaust the container PID limit over multi-day runs.
    returncode = -1
    try:
        with open(WINE_LOG, "wb") as lf:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=lf,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            try:
                returncode = proc.wait(timeout=WINE_TIMEOUT)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except OSError:
                    try:
                        proc.kill()
                    except OSError:
                        pass
                try:
                    proc.wait(timeout=5)
                except Exception:
                    pass
                raise RuntimeError(f"wine64 generate.cjs timed out after {WINE_TIMEOUT}s")
    finally:
        cleanup_wine()

    out_text = ""
    try:
        with open(WINE_LOG, "r", encoding="utf-8", errors="replace") as lf:
            out_text = lf.read().strip()
    except OSError:
        pass

    if returncode != 0:
        raise RuntimeError(f"wine64 generate.cjs exited {returncode}: {out_text[-300:]}")

    if not os.path.exists(TOKEN_TMP):
        raise RuntimeError(f"token output file missing after generate.cjs: {out_text[-300:]}")

    with open(TOKEN_TMP, "r", encoding="utf-8", errors="replace") as f:
        tok = f.read().strip()

    try:
        os.remove(TOKEN_TMP)
    except OSError:
        pass

    if not is_valid_token(tok):
        raise RuntimeError(f"invalid token generated (len={len(tok)})")

    return tok


def push_token(api_key: str, token: str, uid: str = "") -> None:
    if uid:
        url = f"{GATEWAY_URL}/settings/device-token/accounts/{urllib.parse.quote(uid, safe='')}"
    else:
        url = f"{GATEWAY_URL}/settings/device-token"
    payload = json.dumps({"token": token, "ttl_seconds": TTL_SECONDS}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        method="PUT",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        if resp.status < 200 or resp.status >= 300:
            body = resp.read(200).decode("utf-8", errors="replace")
            raise RuntimeError(f"HTTP {resp.status}: {body}")


def run_once() -> bool:
    t0 = time.time()
    token = generate_token()
    gen_ms = int((time.time() - t0) * 1000)

    targets: list[str] = []

    if TOKEN_FILE_OUT:
        write_token_atomic(TOKEN_FILE_OUT, token)
        targets.append(f"file:{TOKEN_FILE_OUT}")

    if PUSH_MODE != "file_only":
        api_key = load_api_key()
        if not api_key:
            log("ERROR: no API key configured (set WB_API_KEY in .env or mount settings.json)")
            return False

        if PUSH_MODE in ("global", "both"):
            push_token(api_key, token, uid="")
            targets.append("global")

        if PUSH_MODE in ("per_account", "both"):
            uids = discover_cn_workbuddy_uids()
            for uid in uids:
                push_token(api_key, token, uid=uid)
                targets.append(uid[:8])

    if not targets:
        log(f"WARN: token generated (len={len(token)}) but no targets matched PUSH_MODE={PUSH_MODE}")
        return False

    with open(HEALTH_FILE, "w", encoding="utf-8") as hf:
        hf.write(str(int(time.time())) + "\n")

    log(f"OK: pushed X-Device-Token len={len(token)}B gen={gen_ms}ms ttl={TTL_SECONDS}s targets=[{', '.join(targets)}]")
    return True


def main() -> int:
    log(
        f"Starting wb-token-feeder: gateway={GATEWAY_URL} mode={PUSH_MODE} "
        f"interval={INTERVAL_SECONDS}s ttl={TTL_SECONDS}s"
    )
    while not _STOP:
        try:
            run_once()
        except urllib.error.HTTPError as exc:
            body = exc.read(200).decode("utf-8", errors="replace") if exc.fp else ""
            log(f"ERROR: gateway HTTP {exc.code}: {body}")
        except Exception as exc:
            log(f"ERROR: cycle failed: {exc}")

        # Sleep in 1s chunks so SIGTERM exits promptly.
        for _ in range(INTERVAL_SECONDS):
            if _STOP:
                break
            time.sleep(1)

    log("wb-token-feeder stopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
