"""
EXPAND tool — reconstructs full prose from an SHM block.
Model is user-selectable and remembered across sessions.
"""

from anthropic import Anthropic
from ..store import Library, Settings, CCRStore

client   = Anthropic()
library  = Library()
settings = Settings()
ccr      = CCRStore()

MODELS = {
    "haiku":  "claude-haiku-4-5-20251001",
    "sonnet": "claude-sonnet-4-6",
    "opus":   "claude-opus-4-6",
}

MODEL_LABELS = {
    "haiku":  "Haiku  (fastest, cheapest)",
    "sonnet": "Sonnet (balanced — recommended)",
    "opus":   "Opus   (highest quality)",
}

EXPAND_SYSTEM = """You are the Shorthand-mem Expansion Engine.
Reconstruct the SHM block into fully fleshed-out, professional documentation in standard markdown prose.

Rules:
- Structure output with clear headings derived from OBJ/SCOPE/GOAL tokens.
- Reconstruct with full declarative confidence. Never use hedging language like
  "it appears that" or "this may mean."
- Honour ! EXCEPT clauses as explicit override conditions in the prose.
- Never invent details not bound by the SHM block.
- Expand DEC tokens as decision records, ACT tokens as action items with owners and dates,
  ESC tokens as escalations, BLOCK tokens as blocker descriptions.
- Output only the expanded document — no preamble, no explanation.
"""


def _resolve_shm(label_or_shm: str) -> tuple[str, str, bool]:
    """
    Returns (shm_block, label_or_empty, is_chunked).
    Accepts a label from the library or a raw SHM block.
    """
    stripped = label_or_shm.strip()

    # Looks like a label (no newlines, no token chars)
    if "\n" not in stripped and not stripped.startswith("@"):
        entry = library.get(stripped)
        if entry and "fuzzy" not in entry:
            return entry["content"], entry["label"], entry.get("chunked", False)

    # Raw SHM block passed directly
    return stripped, "", False


def run_expand(label_or_shm: str, model_key: str = "auto") -> str:
    """
    Main EXPAND entry point.
    model_key: 'haiku' | 'sonnet' | 'opus' | 'auto' (loads from settings)
    Returns formatted result string.
    """
    shm, label, is_chunked = _resolve_shm(label_or_shm)

    if not shm:
        return f"❌ Could not find squeeze `{label_or_shm}`. Run LIST SQUEEZES to see saved entries."

    # Resolve model
    if model_key == "auto":
        model_key = _model_shortname(settings.expand_model)

    model_id    = MODELS.get(model_key, MODELS["sonnet"])
    model_label = MODEL_LABELS.get(model_key, model_key)

    # Run expansion
    msg = client.messages.create(
        model=model_id,
        max_tokens=2048,
        system=EXPAND_SYSTEM,
        messages=[{"role": "user", "content": f"Expand this SHM block:\n\n{shm}"}],
    )
    expanded = msg.content[0].text.strip()

    # Save model preference
    settings.expand_model = model_id

    # Build response
    gap_warning = ""
    if is_chunked:
        gap_warning = (
            "\n\n> ⚠️ **Reconstruction notice:** Original document was compressed in multiple "
            "chunks. This expansion covers the full merged SHM block. If any section seems "
            "incomplete, use `RECALL` to inspect the SHM block directly.\n"
        )

    header = f"_Expanded with {model_label}_\n\n" if label else ""

    return f"{header}{expanded}{gap_warning}"


def run_set_model(model_key: str) -> str:
    """Persist the user's preferred EXPAND model."""
    if model_key not in MODELS:
        valid = ", ".join(MODELS.keys())
        return f"❌ Unknown model `{model_key}`. Valid options: {valid}"
    settings.expand_model = MODELS[model_key]
    return f"✅ EXPAND model preference saved: **{MODEL_LABELS[model_key]}**"


def get_model_preference_prompt() -> str:
    """Return a prompt string for first-run model selection."""
    current = _model_shortname(settings.expand_model)
    lines = [f"**EXPAND model** (current: `{current}`):"]
    for key, label in MODEL_LABELS.items():
        marker = "← current" if key == current else ""
        lines.append(f"  `{key}` — {label} {marker}")
    lines.append("\nReply with `SET MODEL haiku/sonnet/opus` to change.")
    return "\n".join(lines)


def _model_shortname(model_id: str) -> str:
    for key, mid in MODELS.items():
        if mid == model_id:
            return key
    return "sonnet"
