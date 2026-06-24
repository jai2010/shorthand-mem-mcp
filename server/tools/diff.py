"""
DIFF tool — structural token comparison between two saved SHM versions.
Reports added, removed, and changed tokens. Useful for week-over-week SteerCo diffs.
"""

from ..store import Library

library = Library()


def _parse_tokens(shm: str) -> dict[str, str]:
    """
    Parse SHM block into {token_key: full_line} dict.
    token_key is the token type + name (e.g. "RISK(Revenue_Path)").
    Skips the @ASSET metadata header line.
    """
    tokens = {}
    for line in shm.splitlines():
        line = line.strip()
        if not line or line.startswith("@"):
            continue
        # Use first word/token as key for grouping; full line as value
        key = line.split("→")[0].strip() if "→" in line else line[:50]
        tokens[key] = line
    return tokens


def run_diff(label1: str, label2: str) -> str:
    entry1 = library.get(label1)
    entry2 = library.get(label2)

    for label, entry in [(label1, entry1), (label2, entry2)]:
        if not entry:
            return f"❌ Could not find `{label}`. Run `LIST SQUEEZES` to see saved entries."
        if "fuzzy" in entry:
            options = "\n".join(f"  - `{k}`" for k in entry["fuzzy"])
            return f"❓ Ambiguous label `{label}`. Did you mean:\n{options}"

    shm1 = entry1["content"]
    shm2 = entry2["content"]

    tokens1 = _parse_tokens(shm1)
    tokens2 = _parse_tokens(shm2)

    keys1 = set(tokens1.keys())
    keys2 = set(tokens2.keys())

    added   = keys2 - keys1
    removed = keys1 - keys2
    common  = keys1 & keys2
    changed = {k for k in common if tokens1[k] != tokens2[k]}
    unchanged_count = len(common) - len(changed)

    lines = [
        f"## DIFF: `{label1}` → `{label2}`\n",
        f"_{entry1['date']} → {entry2['date']} · {entry1['domain']}_\n",
    ]

    if not added and not removed and not changed:
        lines.append("✅ No structural differences found between the two squeezes.")
        return "\n".join(lines)

    # Summary bar
    lines.append(
        f"**Summary:** "
        f"🟢 {len(added)} added · "
        f"🔴 {len(removed)} removed · "
        f"🟡 {len(changed)} changed · "
        f"⚪ {unchanged_count} unchanged\n"
    )

    if added:
        lines.append("### 🟢 Added")
        for k in sorted(added):
            lines.append(f"  + `{tokens2[k]}`")
        lines.append("")

    if removed:
        lines.append("### 🔴 Removed")
        for k in sorted(removed):
            lines.append(f"  - `{tokens1[k]}`")
        lines.append("")

    if changed:
        lines.append("### 🟡 Changed")
        for k in sorted(changed):
            lines.append(f"  **before:** `{tokens1[k]}`")
            lines.append(f"  **after:**  `{tokens2[k]}`")
            lines.append("")

    return "\n".join(lines)
