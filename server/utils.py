"""
Shared utilities — chunking, token estimation, SHA-8, auto-labelling, fidelity counting.
"""

import re
import hashlib
from datetime import date
from typing import Optional


# ── Token estimation ──────────────────────────────────────────────────────────

def estimate_tokens(text: str) -> int:
    """Rough estimate: ~4 chars per token."""
    return max(1, len(text) // 4)


# ── SHA-8 ─────────────────────────────────────────────────────────────────────

def sha8(label: str) -> str:
    """First 8 chars of SHA-256 of the label. Used for @CCR field."""
    return hashlib.sha256(label.encode()).hexdigest()[:8]


# ── Auto-labelling ────────────────────────────────────────────────────────────

STOPWORDS = {
    "this", "that", "will", "must", "shall", "have", "been", "with", "from",
    "they", "their", "which", "when", "where", "what", "system", "feature",
    "service", "function", "class", "module", "platform", "following", "below",
    "above", "each", "every", "some", "also", "order", "support", "provide",
    "handle", "manage", "ensure", "document", "section", "meeting", "notes",
}

def auto_label(domain: str, text: str) -> str:
    """Generate DOMAIN_topic_YYYY-MM-DD from first sentence of text."""
    today = date.today().isoformat()
    first = re.split(r"[.!\n]", text.strip())[0][:120]
    words = re.findall(r"\b[A-Za-z]{4,}\b", first)
    keywords = [w.lower() for w in words if w.lower() not in STOPWORDS]
    topic = "_".join(keywords[:2]) if keywords else "document"
    return f"{domain}_{topic}_{today}"


# ── Document chunking ─────────────────────────────────────────────────────────

MAX_CHUNK_TOKENS = 3000
MAX_CHUNK_CHARS  = MAX_CHUNK_TOKENS * 4   # ~12 000 chars

SECTION_SPLIT = re.compile(
    r"\n(?=#{1,3}\s|"           # markdown headers: ## Section
    r"\d+\.\s+[A-Z]|"           # numbered: "3. Architecture"
    r"[A-Z][A-Z\s]{3,}:\n)"     # ALL CAPS label: "BACKGROUND:\n"
)

def chunk_document(text: str) -> list[str]:
    """
    Split a document into chunks of ~3 000 tokens each.
    Strategy: section headers → paragraphs → hard split.
    Returns a single-item list if document fits in one chunk.
    """
    if len(text) <= MAX_CHUNK_CHARS:
        return [text]

    # ── Pass 1: section headers ───────────────────────────────────────────────
    sections = [s.strip() for s in SECTION_SPLIT.split(text) if s.strip()]
    chunks = _pack(sections)
    if len(chunks) > 1:
        return chunks

    # ── Pass 2: paragraphs ────────────────────────────────────────────────────
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks = _pack(paragraphs)
    if len(chunks) > 1:
        return chunks

    # ── Pass 3: hard split with 10% overlap ──────────────────────────────────
    overlap = MAX_CHUNK_CHARS // 10
    chunks, start = [], 0
    while start < len(text):
        end = start + MAX_CHUNK_CHARS
        chunks.append(text[start:end].strip())
        start = end - overlap
    return [c for c in chunks if c]


def _pack(segments: list[str]) -> list[str]:
    """Greedily pack segments into chunks ≤ MAX_CHUNK_CHARS."""
    chunks, current = [], ""
    for seg in segments:
        if len(current) + len(seg) + 2 <= MAX_CHUNK_CHARS:
            current = (current + "\n\n" + seg).strip()
        else:
            if current:
                chunks.append(current)
            # Single segment larger than limit → add as-is, will be hard-split later
            current = seg
    if current:
        chunks.append(current)
    return chunks


# ── Fidelity counting ─────────────────────────────────────────────────────────

DATE_RE = re.compile(
    r"\b\d{4}-\d{2}-\d{2}\b"                               # 2024-01-15
    r"|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},?\s+\d{4}\b"
    r"|\bQ[1-4]\s+\d{4}\b"                                 # Q1 2024
    r"|\b\d{1,2}/\d{1,2}/\d{2,4}\b",                       # 01/15/2024
    re.IGNORECASE,
)

AMOUNT_RE = re.compile(
    r"\$[\d,]+(?:\.\d+)?[km]?\b"                           # $1,200 $5k
    r"|\b\d+(?:\.\d+)?%\b"                                  # 80%
    r"|\b\d+(?:\.\d+)?\s*(?:million|billion|thousand)\b"    # 5 million
    r"|\b\d+\s*(?:tokens?|requests?|users?|calls?|hrs?|days?|weeks?)\b",
    re.IGNORECASE,
)

STATUS_RE = re.compile(
    r"\b(?:approved|pending|blocked|complete|completed|on.track|at.risk|"
    r"green|red|amber|open|closed|in.progress|escalated|resolved)\b"
    r"|[🟢🟠🔴🟡⚪]",
    re.IGNORECASE,
)

ENTITY_RE = re.compile(
    r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\b"  # Proper noun phrases (2+ words)
)

def count_fidelity(original: str, shm: str) -> dict:
    """
    Count key entities in the original doc and how many appear in the SHM block.
    Returns counts for dates, amounts, status flags, and named entities.
    """
    def _count(pattern, text):
        return len(set(m.lower() for m in pattern.findall(text)))

    orig_dates    = _count(DATE_RE,   original)
    orig_amounts  = _count(AMOUNT_RE, original)
    orig_statuses = _count(STATUS_RE, original)
    orig_entities = _count(ENTITY_RE, original)

    shm_dates    = _count(DATE_RE,   shm)
    shm_amounts  = _count(AMOUNT_RE, shm)
    shm_statuses = _count(STATUS_RE, shm)
    shm_entities = _count(ENTITY_RE, shm)

    return {
        "dates":    (shm_dates,    orig_dates),
        "amounts":  (shm_amounts,  orig_amounts),
        "statuses": (shm_statuses, orig_statuses),
        "entities": (shm_entities, orig_entities),
    }


def format_fidelity(fidelity: dict) -> str:
    """Render fidelity dict as a single-line report."""
    parts = []
    icons = {
        "dates":    "📅",
        "amounts":  "💰",
        "statuses": "🚦",
        "entities": "👤",
    }
    for key, (captured, total) in fidelity.items():
        flag = "" if total == 0 or captured >= total else " ⚠️"
        parts.append(f"{icons[key]} {captured}/{total} {key}{flag}")
    return "🎯 Fidelity: " + " · ".join(parts)
