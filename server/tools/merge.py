"""
MERGE tool — combine N SHM blocks into one coherent cross-file view.
Concatenates under SCOPE headers. Flags duplicate tokens rather than resolving them.
"""

from datetime import date
from ..store import Library
from ..utils import sha8, estimate_tokens

library = Library()


def run_merge(labels: list[str], output_label: str | None = None) -> str:
    """
    Merge N SHM blocks by label into one.
    Saves the merged block as a new library entry.
    """
    if len(labels) < 2:
        return "❌ MERGE requires at least 2 labels. Usage: `MERGE label1 label2 [label3...]`"

    entries = []
    for label in labels:
        entry = library.get(label)
        if not entry:
            return f"❌ Could not find `{label}`. Run `LIST SQUEEZES` to check."
        if "fuzzy" in entry:
            options = "\n".join(f"  - `{k}`" for k in entry["fuzzy"])
            return f"❓ Ambiguous label `{label}`. Did you mean:\n{options}"
        entries.append(entry)

    # Check domain consistency
    domains = {e["domain"] for e in entries}
    if len(domains) > 1:
        domain_list = ", ".join(domains)
        note = f"⚠️  Merging across domains: {domain_list}\n\n"
    else:
        note = ""
        
    domain = entries[0]["domain"]
    today  = date.today().isoformat()

    # Collect all token lines for duplicate detection
    all_token_lines: list[str] = []
    seen: dict[str, list[str]] = {}   # token_key → [label1, label2, ...]

    for entry in entries:
        for line in entry["content"].splitlines():
            line = line.strip()
            if line and not line.startswith("@"):
                all_token_lines.append((entry["label"], line))
                key = line.split("→")[0].strip()[:60]
                seen.setdefault(key, []).append(entry["label"])

    duplicates = {k: v for k, v in seen.items() if len(v) > 1}

    # Build merged SHM block
    merged_label = output_label or f"{domain}_merged_{today}"
    ccr_hash     = sha8(merged_label)

    parts = [f"@ASSET:{domain} | @TARGET:merged | @CCR:{ccr_hash} | @DATE:{today}"]
    for entry in entries:
        short = entry["label"].replace(f"{domain}_", "").replace(f"_{today}", "")
        parts.append(f"\nSCOPE: {short}")
        for line in entry["content"].splitlines():
            line = line.strip()
            if line and not line.startswith("@"):
                parts.append(f"  {line}")

    merged_shm = "\n".join(parts)

    # Duplicate warnings
    dup_section = ""
    if duplicates:
        dup_lines = []
        for token, src_labels in list(duplicates.items())[:10]:   # cap at 10
            dup_lines.append(f"  ⚠️  `{token}` — appears in: {', '.join(src_labels)}")
        dup_section = (
            f"\n\n**{len(duplicates)} duplicate token(s) detected** "
            f"_(not resolved — review manually)_:\n" + "\n".join(dup_lines)
        )

    # Save
    orig_tokens = sum(e.get("original_tokens", 0) for e in entries)
    comp_tokens = estimate_tokens(merged_shm)
    final_label = library.save(
        merged_label, domain, merged_shm,
        orig_tokens, comp_tokens,
        chunked=False, ccr_hash=ccr_hash,
    )

    source_list = ", ".join(f"`{e['label']}`" for e in entries)
    return (
        f"{note}"
        f"✅ Merged {len(entries)} squeezes → **`{final_label}`**\n"
        f"_Sources: {source_list}_\n\n"
        f"```shm\n{merged_shm}\n```"
        f"{dup_section}"
    )
