"""
SUMMARISE tool — lossy 5-bullet executive summary from an SHM block or label.
Plain English, no DSL tokens. Intended for Slack / email sharing.
"""

from anthropic import Anthropic
from ..store import Library

client  = Anthropic()
library = Library()

HAIKU_MODEL = "claude-haiku-4-5-20251001"

SUMMARISE_SYSTEM = """You are a senior technical writer.
Given an SHM (Shorthand-mem) compressed block, produce a concise executive summary
for a non-technical audience — suitable for sharing in Slack or email.

Output format: exactly 5 bullet points, plain English, no DSL tokens.
Each bullet: one clear sentence. Start each with "•".
No preamble. No sign-off. Just the 5 bullets.
"""


def run_summarise(label_or_shm: str) -> str:
    stripped = label_or_shm.strip()

    # Resolve label → SHM
    if "\n" not in stripped and not stripped.startswith("@"):
        entry = library.get(stripped)
        if not entry:
            return f"❌ Could not find `{stripped}`. Run `LIST SQUEEZES` to check."
        if "fuzzy" in entry:
            options = "\n".join(f"  - `{k}`" for k in entry["fuzzy"])
            return f"❓ Ambiguous label. Did you mean:\n{options}"
        shm   = entry["content"]
        label = entry["label"]
    else:
        shm   = stripped
        label = ""

    msg = client.messages.create(
        model=HAIKU_MODEL,
        max_tokens=512,
        system=SUMMARISE_SYSTEM,
        messages=[{"role": "user", "content": f"Summarise:\n\n{shm}"}],
    )
    summary = msg.content[0].text.strip()

    source_note = f"_Source: `{label}`_\n\n" if label else ""
    return (
        f"{source_note}"
        f"**Executive Summary** _(lossy — for sharing, not reconstruction)_\n\n"
        f"{summary}"
    )
