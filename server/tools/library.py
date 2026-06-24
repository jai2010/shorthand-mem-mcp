"""
Library management tools — LIST, RECALL, SEARCH, DELETE, EXPORT ALL.
"""

from datetime import date
from pathlib import Path
from ..store import Library

library = Library()

OUTPUT_DIR = Path.home() / ".shorthand-mem" / "exports"


def run_list() -> str:
    data = library.list_all()
    if not data:
        return "📭 No squeezes saved yet. Run `SQUEEZE` to create one."

    header = (
        f"| # | Label | Domain | Date | Original | Compressed | Saved |\n"
        f"|---|-------|--------|------|----------|------------|-------|\n"
    )
    rows = []
    for i, (label, e) in enumerate(data.items(), 1):
        orig = e.get("original_tokens", "—")
        comp = e.get("compressed_tokens", "—")
        if isinstance(orig, int) and isinstance(comp, int) and orig > 0:
            pct = f"{round((1 - comp / orig) * 100)}%"
            orig_s = f"~{orig:,} tok"
            comp_s = f"~{comp:,} tok"
        else:
            pct = "—"
            orig_s = "—"
            comp_s = "—"
        chunked = " 🧩" if e.get("chunked") else ""
        rows.append(
            f"| {i} | `{label}`{chunked} | {e['domain']} | {e['date']} "
            f"| {orig_s} | {comp_s} | {pct} |"
        )

    total = len(data)
    total_saved = sum(
        e.get("original_tokens", 0) - e.get("compressed_tokens", 0)
        for e in data.values()
    )
    footer = (
        f"\n_{total} squeeze(s) · ~{total_saved:,} tokens saved in total_\n"
        f"_🧩 = chunked document_"
    )
    return header + "\n".join(rows) + footer


def run_recall(label: str) -> str:
    entry = library.get(label)
    if not entry:
        return f"❌ No squeeze found for `{label}`. Run `LIST SQUEEZES` to see all entries."
    if "fuzzy" in entry:
        options = "\n".join(f"  - `{k}`" for k in entry["fuzzy"])
        return f"❓ No exact match for `{label}`. Did you mean:\n{options}"

    orig = entry.get("original_tokens", "—")
    comp = entry.get("compressed_tokens", "—")
    pct  = (
        f"{round((1 - comp / orig) * 100)}%"
        if isinstance(orig, int) and isinstance(comp, int) and orig > 0
        else "—"
    )
    chunked_note = " _(chunked document)_" if entry.get("chunked") else ""
    header = (
        f"**{entry['label']}** · {entry['domain']} · {entry['date']} · "
        f"~{orig} → ~{comp} tokens ({pct} reduction){chunked_note}\n\n"
    )
    return f"{header}```shm\n{entry['content']}\n```"


def run_search(keyword: str) -> str:
    """
    Keyword search across label, domain, and content.
    Token-level search: if keyword looks like a DSL token prefix
    (e.g. 'RISK(', 'REQ:', 'DEC('), matches are highlighted.
    """
    results = library.search(keyword)
    if not results:
        return f"🔍 No matches for `{keyword}`."

    is_token = any(
        keyword.upper().startswith(t)
        for t in ["REQ:", "RULE:", "RISK(", "DEP(", "ERR(", "OBJ(",
                  "GOAL(", "DEC(", "ACT(", "ESC(", "BLOCK(", "HYP(",
                  "METH(", "RESULT(", "LIMIT(", "SCOPE:"]
    )
    search_type = "token-level" if is_token else "keyword"

    header = (
        f"🔍 {len(results)} match(es) for `{keyword}` _{search_type} search_\n\n"
        f"| # | Label | Domain | Date | Match preview |\n"
        f"|---|-------|--------|------|---------------|\n"
    )
    rows = []
    for i, (label, e) in enumerate(results.items(), 1):
        # Find matching line for token-level search
        if is_token:
            matching_lines = [
                l.strip() for l in e["content"].splitlines()
                if keyword.lower() in l.lower()
            ]
            preview = matching_lines[0][:70] if matching_lines else "—"
        else:
            preview = e["content"].replace("\n", " ")[:70]
        rows.append(
            f"| {i} | `{label}` | {e['domain']} | {e['date']} | {preview}... |"
        )
    return header + "\n".join(rows)


def run_delete(label: str, confirmed: bool = False) -> str:
    entry = library.get(label)
    if not entry or "fuzzy" in entry:
        if not entry:
            return f"❌ No squeeze found for `{label}`."
        options = "\n".join(f"  - `{k}`" for k in entry["fuzzy"])
        return f"❓ No exact match. Did you mean:\n{options}"

    if not confirmed:
        return (
            f"⚠️  Are you sure you want to delete `{label}`? "
            f"This removes it from memory permanently.\n"
            f"Reply `DELETE {label} CONFIRM` to proceed."
        )

    library.delete(label)
    return f"🗑️  Deleted `{label}`."


def run_export() -> str:
    data = library.list_all()
    if not data:
        return "📭 Nothing to export — library is empty."

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    today    = date.today().isoformat()
    out_path = OUTPUT_DIR / f"shm-export-{today}.shm"
    content  = library.export_all()
    out_path.write_text(content)

    return (
        f"✅ Exported **{len(data)}** squeeze(s) → `{out_path}`\n"
        f"_{out_path.stat().st_size:,} bytes_"
    )
