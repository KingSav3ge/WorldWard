# Iteration 16 UI fixture: create (or delete) a TEST_ campaign for delivered@resend.dev. Usage: create | delete <cid>
import os
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_worldward_engine import create_hyw  # noqa: E402

API = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/") + "/api"
tok = requests.post(f"{API}/auth/login", json={"email": "delivered@resend.dev", "password": "Passw0rd!"}, timeout=60).json()["token"]
h = {"Authorization": f"Bearer {tok}"}
if sys.argv[1] == "create":
    print("CID", create_hyw(h))
else:
    cid = sys.argv[2]
    print(requests.post(f"{API}/ww/campaigns/{cid}/trash", headers=h, timeout=60).status_code,
          requests.delete(f"{API}/ww/campaigns/{cid}", headers=h, timeout=60).status_code)
