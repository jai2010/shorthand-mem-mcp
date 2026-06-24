"""
SQUEEZE tool — Haiku compression with chunking and fidelity scoring.
"""

import re
from anthropic import Anthropic
from ..utils import (
    estimate_tokens, auto_label, sha8,
    chunk_document, count_fidelity, format_fidelity,
)
from ..store import Library, CCRStore

HAIKU_MODEL = "claude-haiku-4-5-20251001"

client  = Anthropic()
library = Library()
ccr     = CCRStore()

SYSTEM_PROMPT = """You are the Shorthand-mem Semantic Compacting Engine v2.0.
Compress the document into a hyper-dense SHM DSL block following these exact rules.

═══ TOKEN TAXONOMY ════════════════════════════════════════════
UNIVERSAL (all domains):
  OBJ(Name)                    — core entity, system, or actor
  SCOPE: Name                  — module or domain boundary
  GOAL(Action)                 — primary intent
  REQ: action()                — strict functional mandate
  RULE: constraint             — business logic, rate limit, guardrail
  DEP(X)                       — dependency (++ = hard/critical)
  RISK(Factor)                 — failure mode or bottleneck (++ = high severity)
  ERR(Type) → THROW(Behaviour) — failure boundary

CONDITIONAL SYNTAX:
  IF (condition) → THEN (action) ! EXCEPT (override)
  ELSE → (fallback)

PAPER domain:
  HYP(Statement)   METH(Approach)   RESULT(Finding)   LIMIT(Scope)

MEETING domain:
  DEC(Decision)                       — decision made
  ACT(Owner → Action → Date)          — action item with owner and due date
  ESC(Risk → Owner)                   — escalation raised
  BLOCK(Item → Blocker → ETA)         — blocker with ETA

═══ EXECUTION PIPELINE ════════════════════════════════════════
Step 1 — Structural Extraction
  Map top-level sections to SCOPE blocks. Ignore boilerplate and transitions.

Step 2 — High-Density Translation
  Rewrite every sentence into token-mapped assertions.
  Preserve ALL numbers, dates, amounts, SLAs, rate limits, names, and error codes exactly.
  Never approximate a precise value. Never omit a bypass flag — use ! EXCEPT.
  PRD:     prioritise dependencies, compliance rules, overrides.
  CODE:    isolate signatures, types, contracts. Strip loop internals and logging.
  PAPER:   capture all benchmark figures exactly. Use PAPER tokens.
  MEETING: use DEC/ACT/ESC/BLOCK tokens. Preserve owners, dates, ETAs exactly.

Step 3 — Metadata Header
  First line of output MUST be:
  @ASSET:{DOMAIN} | @TARGET:60-80% | @CCR:{CCR_HASH} | @DATE:{DATE}

═══ OUTPUT RULES ══════════════════════════════════════════════
- Output ONLY the raw SHM block. No preamble. No commentary. No code fences.
- Never invent details absent from the source.
- Preserve status indicators (🟢🟠🔴) exactly as-is.
"""

DOMAIN_HINTS = {
    "PRD":     "Focus on cross-system dependencies, compliance rules, and override conditions.",
    "CODE":    "Isolate function signatures, parameter contracts, schemas, API surface.",
    "PAPER":   "Use PAPER tokens. Capture all benchmark figures exactly.",
    "MEETING": "Use DEC/ACT/ESC/BLOCK tokens. Preserve owners, dates, and ETAs exactly.",
}


def _squeeze_chunk(
    content: str,
    domain: str,
    ccr_hash: str,
    today: str,
    chunk_num: int,
    total_chunks: int,
) -> str:
    """Send one chunk to Haiku and return the raw SHM block."""
    chunk_note = (
        f"\n\n[CHUNK {chunk_num}/{total_chunks} — merge under SCOPE header]"
        if total_chunks > 1 else ""
    )
    user_msg = (
        f"Domain hint: {DOMAIN_HINTS.get(domain, '')}\n"
        f"CCR hash for header: {ccr_hash}\n"
        f"Today's date: {today}\n"
        f"Domain: {domain}\n"
        f"{chunk_note}\n\n"
        f"SQUEEZE:\n{content}"
    )
    msg = client.messages.create(
        model=HAIKU_MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_msg}],
    )
    raw = msg.content[0].text.strip()
    # Strip code fences if model wrapped output
    raw = re.sub(r"^```[a-z]*\n?", "", raw)
    raw = re.sub(r"\n?```$", "", raw)
    return raw.strip()


def _merge_chunks(chunks_shm: list[str], domain: str, ccr_hash: str, today: str) -> str:
    """Merge N SHM chunks into one block with SCOPE headers."""
    if len(chunks_shm) == 1:
        return chunks_shm[0]

    parts = [f"@ASSET:{domain} | @TARGET:60-80% | @CCR:{ccr_hash} | @DATE:{today}"]
    for i, shm in enumerate(chunks_shm, 1):
        # Strip the metadata header from each chunk (we'll use a single top-level one)
        lines = [l for l in shm.splitlines() if not l.startswith("@ASSET:")]
        parts.append(f"\nSCOPE: Chunk_{i}/{len(chunks_shm)}")
        parts.extend(lines)

    return "\n".join(parts)


def run_squeeze(content: str, domain: str) -> str:
    """
    Main SQUEEZE entry point. Returns a formatted result string for the skill to display.
    """
    from datetime import date as date_cls

    today       = date_cls.today().isoformat()
    orig_tokens = estimate_tokens(content)
    chunks      = chunk_document(content)
    n_chunks    = len(chunks)
    label       = auto_label(domain, content)
    ccr_hash    = sha8(label)

    # Warn if chunking
    chunk_warning = ""
    if n_chunks > 1:
        chunk_warning = (
            f"\n⚠️  Document exceeds single-context limit (~3 000 tokens). "
            f"Squeezing in {n_chunks} chunks and merging...\n"
        )

    # Squeeze each chunk
    chunks_shm = []
    for i, chunk in enumerate(chunks, 1):
        shm_chunk = _squeeze_chunk(chunk, domain, ccr_hash, today, i, n_chunks)
        chunks_shm.append(shm_chunk)

    # Merge
    shm = _merge_chunks(chunks_shm, domain, ccr_hash, today)

    # Fidelity
    fidelity      = count_fidelity(content, shm)
    fidelity_line = format_fidelity(fidelity)

    # Stats
    comp_tokens = estimate_tokens(shm)
    reduction   = round((1 - comp_tokens / orig_tokens) * 100)
    chunk_note  = f" — {n_chunks} chunks merged" if n_chunks > 1 else ""

    # Save originals to CCR
    ccr.save(ccr_hash, content)

    # Save to library
    final_label = library.save(
        label, domain, shm,
        orig_tokens, comp_tokens,
        chunked=(n_chunks > 1),
        ccr_hash=ccr_hash,
    )

    # Build response
    return (
        f"{chunk_warning}"
        f"```shm\n{shm}\n```\n\n"
        f"📊 Compression: ~{orig_tokens} → ~{comp_tokens} tokens "
        f"({reduction}% reduction{chunk_note})\n"
        f"{fidelity_line}\n"
        f"💾 Saved as `{final_label}`\n"
        f"_Reply with a new name to rename, or continue with another command._"
    )
