"""
Persistent storage layer.
  Library   — ~/.shorthand-mem/library.json
  Settings  — ~/.shorthand-mem/settings.json
  CCRStore  — ~/.shorthand-mem/ccr/{hash}.orig
"""

import json
from datetime import date
from pathlib import Path
from typing import Optional

SHM_DIR     = Path.home() / ".shorthand-mem"
LIB_PATH    = SHM_DIR / "library.json"
SET_PATH    = SHM_DIR / "settings.json"
CCR_DIR     = SHM_DIR / "ccr"


def _ensure_dirs():
    SHM_DIR.mkdir(parents=True, exist_ok=True)
    CCR_DIR.mkdir(parents=True, exist_ok=True)


# ── Library ───────────────────────────────────────────────────────────────────

class Library:
    def __init__(self):
        _ensure_dirs()
        self._data: dict = self._load()

    def _load(self) -> dict:
        if LIB_PATH.exists():
            with open(LIB_PATH) as f:
                return json.load(f)
        return {}

    def _flush(self):
        with open(LIB_PATH, "w") as f:
            json.dump(self._data, f, indent=2)

    def save(
        self,
        label: str,
        domain: str,
        content: str,
        original_tokens: int,
        compressed_tokens: int,
        chunked: bool = False,
        ccr_hash: str = "00000000",
    ) -> str:
        final = self._unique_label(label)
        self._data[final] = {
            "domain":            domain,
            "date":              date.today().isoformat(),
            "content":           content,
            "original_tokens":   original_tokens,
            "compressed_tokens": compressed_tokens,
            "chunked":           chunked,
            "ccr_hash":          ccr_hash,
        }
        self._flush()
        return final

    def rename(self, old: str, new: str) -> bool:
        if old not in self._data:
            return False
        self._data[new] = self._data.pop(old)
        self._flush()
        return True

    def delete(self, label: str) -> bool:
        if label not in self._data:
            return False
        del self._data[label]
        self._flush()
        return True

    def get(self, label: str) -> Optional[dict]:
        """Exact match, then fuzzy."""
        if label in self._data:
            return {"label": label, **self._data[label]}
        matches = {k: v for k, v in self._data.items() if label.lower() in k.lower()}
        if len(matches) == 1:
            k = list(matches)[0]
            return {"label": k, **matches[k]}
        if matches:
            return {"fuzzy": list(matches.keys())}
        return None

    def search(self, keyword: str) -> dict:
        """
        Search by keyword across label, domain, and content.
        If keyword starts with a DSL token prefix (REQ:, RISK(, etc.)
        it also does token-level search within the SHM block.
        """
        kw = keyword.lower()
        results = {}
        for label, entry in self._data.items():
            if (
                kw in label.lower()
                or kw in entry["domain"].lower()
                or kw in entry["content"].lower()
            ):
                results[label] = entry
        return results

    def list_all(self) -> dict:
        return dict(self._data)

    def export_all(self) -> str:
        parts = []
        for label, entry in self._data.items():
            header = (
                f"# {label}  "
                f"[domain:{entry['domain']} | date:{entry['date']} | "
                f"orig:{entry['original_tokens']}tok | "
                f"comp:{entry['compressed_tokens']}tok]"
            )
            parts.append(f"{header}\n{entry['content']}")
        return "\n---\n".join(parts)

    def _unique_label(self, label: str) -> str:
        if label not in self._data:
            return label
        v = 2
        while f"{label}_v{v}" in self._data:
            v += 1
        return f"{label}_v{v}"


# ── Settings ──────────────────────────────────────────────────────────────────

class Settings:
    DEFAULTS = {
        "expand_model": "claude-sonnet-4-6",
    }

    def __init__(self):
        _ensure_dirs()
        self._data: dict = self._load()

    def _load(self) -> dict:
        if SET_PATH.exists():
            with open(SET_PATH) as f:
                return json.load(f)
        return dict(self.DEFAULTS)

    def _flush(self):
        with open(SET_PATH, "w") as f:
            json.dump(self._data, f, indent=2)

    def get(self, key: str):
        return self._data.get(key, self.DEFAULTS.get(key))

    def set(self, key: str, value):
        self._data[key] = value
        self._flush()

    @property
    def expand_model(self) -> str:
        return self._data.get("expand_model", self.DEFAULTS["expand_model"])

    @expand_model.setter
    def expand_model(self, model: str):
        self._data["expand_model"] = model
        self._flush()

    @property
    def expand_model_set(self) -> bool:
        """False if still at factory default — triggers first-run prompt."""
        return "expand_model" in self._data and SET_PATH.exists()


# ── CCR Store ─────────────────────────────────────────────────────────────────

class CCRStore:
    """Cache originals locally so EXPAND can do a perfect reconstruction."""

    def save(self, ccr_hash: str, content: str):
        _ensure_dirs()
        (CCR_DIR / f"{ccr_hash}.orig").write_text(content)

    def get(self, ccr_hash: str) -> Optional[str]:
        path = CCR_DIR / f"{ccr_hash}.orig"
        if path.exists():
            return path.read_text()
        return None

    def exists(self, ccr_hash: str) -> bool:
        return (CCR_DIR / f"{ccr_hash}.orig").exists()
