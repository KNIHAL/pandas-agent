"""Keep the test suite away from the real app data folder.

desktop_runtime.main opens its SQLite stores (and may migrate ~/.panda-agent) at import
time, so this has to be set before any test module imports it.
"""
import atexit
import os
import shutil
import tempfile

_APP_DIR = tempfile.mkdtemp(prefix="causly-test-app-")
os.environ.setdefault("CAUSLY_APP_DIR", _APP_DIR)
# Starlette's TestClient talks to the app as host "testserver".
os.environ.setdefault("CAUSLY_ALLOWED_HOSTS", "testserver")
atexit.register(shutil.rmtree, _APP_DIR, ignore_errors=True)
