"""
Where your data lives.

- On your own computer (no secrets set): trades, memos and notes are saved
  as plain files in the `data/` and `memos/` folders.
- When hosted (Supabase keys set in Streamlit secrets): the same data is
  saved in a free Supabase database, so it survives app restarts.

The rest of the app only talks to the `store` object, so it does not care
which one is used.
"""

import base64
import hmac
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

TRADE_COLUMNS = [
    "date", "instrument", "direction", "entry", "stop", "exit",
    "risk_pct", "r_multiple", "result_pct", "memo", "notes",
]
NUMERIC_COLUMNS = ["entry", "stop", "exit", "risk_pct", "r_multiple", "result_pct"]
NOTE_COLUMNS = ["date", "fedwatch", "cot", "view"]
POSTMORTEM_MARK = "## 7. Post-mortem"
IMAGE_REF = re.compile(r"!\[([^\]]*)\]\((images/[^)]+)\)")


class StorageError(Exception):
    """Raised when the database can't be reached or rejects a request."""


def _clean_trades(df: pd.DataFrame) -> pd.DataFrame:
    for col in TRADE_COLUMNS:
        if col not in df.columns:
            df[col] = None
    df = df[TRADE_COLUMNS].copy()
    df["date"] = pd.to_datetime(df["date"])
    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


# ---------------------------------------------------------------
# Local files
# ---------------------------------------------------------------
class LocalStore:
    name = "Local files"
    hosted = False

    def __init__(self, base: Path):
        self.memo_dir = base / "memos"
        self.data_dir = base / "data"
        self.memo_dir.mkdir(exist_ok=True)
        self.data_dir.mkdir(exist_ok=True)
        self.trades_file = self.data_dir / "trade_log.csv"
        self.notes_file = self.data_dir / "daily_notes.csv"
        self.settings_file = self.data_dir / "dashboard.json"

    # trades
    def read_trades(self) -> pd.DataFrame:
        if self.trades_file.exists():
            return _clean_trades(pd.read_csv(self.trades_file))
        return _clean_trades(pd.DataFrame(columns=TRADE_COLUMNS))

    def add_trade(self, row: dict):
        new = pd.DataFrame([row], columns=TRADE_COLUMNS)
        if self.trades_file.exists():
            existing = pd.read_csv(self.trades_file)
            if not existing.empty:
                new = pd.concat([existing, new], ignore_index=True)
        new.to_csv(self.trades_file, index=False)

    def delete_last_trade(self):
        if self.trades_file.exists():
            pd.read_csv(self.trades_file).iloc[:-1].to_csv(self.trades_file, index=False)

    # memos
    def memo_names(self) -> list:
        return sorted(
            (p.name for p in self.memo_dir.glob("*.md") if not p.name.startswith("EXAMPLE")),
            reverse=True,
        )

    def read_memo(self, name: str) -> str:
        path = self.memo_dir / name
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def all_memos(self) -> list:
        return [(n, self.read_memo(n)) for n in self.memo_names()]

    def save_memo(self, name: str, content: str):
        (self.memo_dir / name).write_text(content, encoding="utf-8")

    def has_postmortem(self) -> bool:
        return any(POSTMORTEM_MARK in self.read_memo(n) for n in self.memo_names())

    # chart screenshots (saved in memos/images/ and linked inside the memo file)
    def add_memo_images(self, name: str, images: list):
        """images: list of (caption, jpeg_bytes)."""
        img_dir = self.memo_dir / "images"
        img_dir.mkdir(exist_ok=True)
        stem = name.removesuffix(".md")
        count = len(list(img_dir.glob(f"{stem}-*.jpg")))
        lines = []
        for i, (caption, data) in enumerate(images, start=count + 1):
            fname = f"{stem}-{i}.jpg"
            (img_dir / fname).write_bytes(data)
            clean = re.sub(r"[\[\]\n\r]", " ", caption).strip() or f"Chart {i}"
            lines.append(f"![{clean}](images/{fname})")
        text = self.read_memo(name)
        if "## Charts" not in text:
            text += "\n## Charts\n"
        self.save_memo(name, text.rstrip("\n") + "\n" + "\n".join(lines) + "\n")

    def memo_images(self, name: str) -> list:
        out = []
        for caption, rel in IMAGE_REF.findall(self.read_memo(name)):
            path = self.memo_dir / rel
            if path.exists():
                out.append((caption, path.read_bytes()))
        return out

    # daily notes
    def read_notes(self) -> pd.DataFrame:
        if self.notes_file.exists():
            return pd.read_csv(self.notes_file)
        return pd.DataFrame(columns=NOTE_COLUMNS)

    def add_note(self, row: dict):
        new = pd.DataFrame([row], columns=NOTE_COLUMNS)
        if self.notes_file.exists():
            existing = pd.read_csv(self.notes_file)
            if not existing.empty:
                new = pd.concat([existing, new], ignore_index=True)
        new.to_csv(self.notes_file, index=False)

    # dashboard layout
    def get_widgets(self):
        if self.settings_file.exists():
            try:
                return json.loads(self.settings_file.read_text(encoding="utf-8")).get("widgets")
            except (ValueError, OSError):
                return None
        return None

    def set_widgets(self, widgets: list):
        self.settings_file.write_text(json.dumps({"widgets": widgets}), encoding="utf-8")


# ---------------------------------------------------------------
# Supabase (talks to its REST API directly, no extra package needed)
# ---------------------------------------------------------------
class SupabaseStore:
    name = "Supabase"
    hosted = True

    def __init__(self, url: str, key: str):
        self.base = url.rstrip("/") + "/rest/v1"
        self.headers = {"apikey": key, "Content-Type": "application/json"}
        # Older "service_role" keys are JWTs (start with "eyJ") and are also sent as a
        # Bearer token. Newer "secret" keys (start with "sb_secret_") go in apikey only.
        if not key.startswith("sb_"):
            self.headers["Authorization"] = f"Bearer {key}"

    def _call(self, method, table, params=None, body=None, prefer=None):
        headers = dict(self.headers)
        if prefer:
            headers["Prefer"] = prefer
        try:
            r = requests.request(
                method, f"{self.base}/{table}", headers=headers,
                params=params, json=body, timeout=20,
            )
        except requests.RequestException as err:
            raise StorageError(f"Could not reach Supabase: {err}") from err
        if r.status_code >= 400:
            raise StorageError(f"Supabase error {r.status_code} on '{table}': {r.text[:300]}")
        return r.json() if r.text else None

    def _select(self, table, params):
        """Read every row, 1000 at a time (Supabase's default page size)."""
        rows, offset = [], 0
        while True:
            page = self._call("GET", table, {**params, "limit": 1000, "offset": offset})
            rows += page
            if len(page) < 1000:
                return rows
            offset += 1000

    # trades
    def read_trades(self) -> pd.DataFrame:
        rows = self._select("trades", {"select": "*", "order": "date.asc,id.asc"})
        return _clean_trades(pd.DataFrame(rows) if rows else pd.DataFrame(columns=TRADE_COLUMNS))

    def add_trade(self, row: dict):
        self._call("POST", "trades", body=row, prefer="return=minimal")

    def delete_last_trade(self):
        rows = self._call("GET", "trades", {"select": "id", "order": "id.desc", "limit": 1})
        if rows:
            self._call("DELETE", "trades", {"id": f"eq.{rows[0]['id']}"}, prefer="return=minimal")

    # memos
    def memo_names(self) -> list:
        return [r["name"] for r in self._select("memos", {"select": "name", "order": "name.desc"})]

    def read_memo(self, name: str) -> str:
        rows = self._call("GET", "memos", {"select": "content", "name": f"eq.{name}"})
        return rows[0]["content"] if rows else ""

    def all_memos(self) -> list:
        rows = self._select("memos", {"select": "name,content", "order": "name.desc"})
        return [(r["name"], r["content"]) for r in rows]

    def save_memo(self, name: str, content: str):
        self._call(
            "POST", "memos", {"on_conflict": "name"},
            body={"name": name, "content": content,
                  "updated_at": datetime.now(timezone.utc).isoformat()},
            prefer="resolution=merge-duplicates,return=minimal",
        )

    def has_postmortem(self) -> bool:
        rows = self._call("GET", "memos", {
            "select": "name", "content": f"ilike.*{POSTMORTEM_MARK}*", "limit": 1,
        })
        return bool(rows)

    # chart screenshots (stored as text inside the memo_images table)
    def add_memo_images(self, name: str, images: list):
        for caption, data in images:
            self._call("POST", "memo_images", body={
                "memo_name": name, "caption": caption,
                "data": base64.b64encode(data).decode("ascii"),
            }, prefer="return=minimal")

    def memo_images(self, name: str) -> list:
        rows = self._select("memo_images", {
            "select": "caption,data", "memo_name": f"eq.{name}", "order": "id.asc",
        })
        return [(r["caption"] or "", base64.b64decode(r["data"])) for r in rows]

    # daily notes
    def read_notes(self) -> pd.DataFrame:
        rows = self._select("daily_notes", {"select": ",".join(NOTE_COLUMNS), "order": "id.asc"})
        return pd.DataFrame(rows, columns=NOTE_COLUMNS) if rows else pd.DataFrame(columns=NOTE_COLUMNS)

    def add_note(self, row: dict):
        self._call("POST", "daily_notes", body=row, prefer="return=minimal")

    # dashboard layout
    def get_widgets(self):
        rows = self._call("GET", "settings", {"select": "value", "key": "eq.widgets"})
        return rows[0]["value"] if rows else None

    def set_widgets(self, widgets: list):
        self._call(
            "POST", "settings", {"on_conflict": "key"},
            body={"key": "widgets", "value": widgets},
            prefer="resolution=merge-duplicates,return=minimal",
        )


# ---------------------------------------------------------------
# Choosing the store, and who may edit
# ---------------------------------------------------------------
def _secret(*path):
    try:
        node = st.secrets
        for part in path:
            node = node[part]
        return node
    except Exception:
        return None


@st.cache_resource
def get_store(base_dir: str):
    url, key = _secret("supabase", "url"), _secret("supabase", "key")
    if url and key:
        return SupabaseStore(str(url), str(key))
    return LocalStore(Path(base_dir))


def password_is_set() -> bool:
    return bool(_secret("owner_password"))


def is_owner(store) -> bool:
    """Local use: always the owner. Hosted: only after entering the password.
    If the app is hosted but no password is set, nobody can edit (safe default)."""
    if not password_is_set():
        return not store.hosted
    return bool(st.session_state.get("owner", False))


def try_unlock(entered: str) -> bool:
    ok = hmac.compare_digest(str(entered).encode(), str(_secret("owner_password")).encode())
    st.session_state["owner"] = ok
    return ok


def log_out():
    st.session_state["owner"] = False
