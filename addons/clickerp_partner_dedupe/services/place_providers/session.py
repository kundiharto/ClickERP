import threading
import time
import uuid


class SessionTokenStore:
    """Token sesi uuid4 per kunci (mis. uid): sama untuk semua autocomplete dalam satu sesi, dirotasi setelah satu details.
    Disimpan di memori proses (kedaluwarsa 3 menit); beda worker → token beda (hanya memengaruhi penagihan, bukan hasil)."""

    def __init__(self, ttl=180, clock=time.monotonic):
        self._ttl, self._clock, self._data, self._lock = ttl, clock, {}, threading.Lock()

    def get(self, key):
        now = self._clock()
        with self._lock:
            tok = self._data.get(key)
            if not tok or now - tok[1] > self._ttl:
                tok = (str(uuid.uuid4()), now)
                self._data[key] = tok
            return tok[0]

    def rotate(self, key):
        with self._lock:
            self._data.pop(key, None)
        return self.get(key)
