import obd
import time
import threading
from config import OBD_PORT

# ── OBD Connection Manager ────────────────────────────────────────────────────
# Non-blocking. App starts immediately regardless of OBD status.
# Connection is attempted in background and retried every 5s.
# All other modules call get_connection() — returns None if not connected.
# ─────────────────────────────────────────────────────────────────────────────

_connection  = None
_connected   = False
_connecting  = False
_lock        = threading.Lock()


def get_connection():
    """Return the active OBD connection, or None if not connected."""
    with _lock:
        return _connection if _connected else None


def is_connected() -> bool:
    with _lock:
        return _connected


def is_connecting() -> bool:
    with _lock:
        return _connecting


def get_status() -> dict:
    with _lock:
        return {
            "connected":  _connected,
            "connecting": _connecting,
            "port":       OBD_PORT,
        }


def connect_async():
    """Trigger a background connection attempt (safe to call multiple times)."""
    global _connecting
    with _lock:
        if _connected or _connecting:
            return
        _connecting = True
    threading.Thread(target=_connect_loop, daemon=True).start()


def _connect_loop():
    """Background thread — keeps retrying until connected."""
    global _connection, _connected, _connecting

    print(f"[OBD] Connecting to {OBD_PORT} …")
    while True:
        try:
            conn = obd.OBD(OBD_PORT, fast=False)
            if conn.is_connected():
                with _lock:
                    _connection  = conn
                    _connected   = True
                    _connecting  = False
                print("[OBD] Connected ✓")
                return
        except Exception as e:
            print(f"[OBD] Connection failed: {e}")

        time.sleep(5)


def disconnect():
    global _connection, _connected, _connecting
    with _lock:
        if _connection:
            try:
                _connection.close()
            except Exception:
                pass
        _connection  = None
        _connected   = False
        _connecting  = False
    print("[OBD] Disconnected")


# Legacy shim — used by old code that calls create_connection() directly.
# Returns None immediately instead of blocking forever.
def create_connection():
    connect_async()
    return None