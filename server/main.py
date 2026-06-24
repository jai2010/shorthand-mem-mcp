"""
shorthand-mem MCP Server v2.0
Run with: python -m server.main
"""

from fastmcp import FastMCP
from .tools.squeeze    import run_squeeze
from .tools.expand     import run_expand, run_set_model, get_model_preference_prompt
from .tools.library    import run_list, run_recall, run_search, run_delete, run_export
from .tools.diff       import run_diff
from .tools.merge      import run_merge
from .tools.summarise  import run_summarise

mcp = FastMCP("shorthand-mem v2.0")


# ── SQUEEZE ───────────────────────────────────────────────────────────────────

@mcp.tool()
def shm_squeeze(content: str, domain: str) -> str:
    """
    Compress a document into SHM notation using Claude Haiku.
    Automatically chunks documents exceeding ~3 000 tokens.
    Includes fidelity score (dates, amounts, entities, status flags preserved).
    Saves to persistent library and returns the SHM block with compression stats.

    Args:
        content: The raw document text to compress.
        domain:  One of PRD | CODE | PAPER | MEETING
    """
    return run_squeeze(content, domain.upper())


# ── EXPAND ────────────────────────────────────────────────────────────────────

@mcp.tool()
def shm_expand(label_or_shm: str, model: str = "auto") -> str:
    """
    Reconstruct full prose from an SHM block or saved label.
    Model preference is remembered across sessions.
    Adds a gap warning if the original was a chunked document.

    Args:
        label_or_shm: A library label (e.g. PRD_billing_2025-06-24) or raw SHM block.
        model:        haiku | sonnet | opus | auto (uses saved preference, default sonnet)
    """
    return run_expand(label_or_shm, model)


@mcp.tool()
def shm_set_model(model: str) -> str:
    """
    Set the preferred model for EXPAND operations.
    Saved persistently — applies to all future EXPAND calls until changed.

    Args:
        model: haiku | sonnet | opus
    """
    return run_set_model(model)


@mcp.tool()
def shm_model_info() -> str:
    """Show the current EXPAND model preference and available options."""
    return get_model_preference_prompt()


# ── LIBRARY ───────────────────────────────────────────────────────────────────

@mcp.tool()
def shm_list() -> str:
    """
    List all saved squeezes as a table with compression stats.
    Shows: label, domain, date, original tokens, compressed tokens, % saved.
    """
    return run_list()


@mcp.tool()
def shm_recall(label: str) -> str:
    """
    Retrieve a saved squeeze by label.
    Supports partial label matching if no exact match is found.

    Args:
        label: The squeeze label (e.g. PRD_billing_2025-06-24)
    """
    return run_recall(label)


@mcp.tool()
def shm_search(keyword: str) -> str:
    """
    Search across all saved squeezes by keyword or DSL token prefix.
    Token-level search: prefix with a DSL token (e.g. 'RISK(' or 'REQ:')
    to find all instances of that token type across the entire library.

    Args:
        keyword: Plain keyword or DSL token prefix (e.g. 'RISK(', 'REQ:', 'DEC(')
    """
    return run_search(keyword)


@mcp.tool()
def shm_delete(label: str, confirmed: bool = False) -> str:
    """
    Delete a squeeze from the library.
    Requires confirmed=True to actually delete (prevents accidental deletion).
    First call without confirmed returns a confirmation prompt.

    Args:
        label:     The squeeze label to delete.
        confirmed: Must be True to execute the deletion.
    """
    return run_delete(label, confirmed)


@mcp.tool()
def shm_export() -> str:
    """
    Export all saved squeezes to a single .shm file.
    Writes to ~/.shorthand-mem/exports/shm-export-YYYY-MM-DD.shm
    """
    return run_export()


# ── DIFF ──────────────────────────────────────────────────────────────────────

@mcp.tool()
def shm_diff(label1: str, label2: str) -> str:
    """
    Structural diff between two saved SHM versions.
    Reports added, removed, and changed tokens with 🟢🔴🟡 markers.
    Useful for week-over-week document comparisons (e.g. SteerCo updates).

    Args:
        label1: First (older) squeeze label.
        label2: Second (newer) squeeze label.
    """
    return run_diff(label1, label2)


# ── MERGE ─────────────────────────────────────────────────────────────────────

@mcp.tool()
def shm_merge(labels: list[str], output_label: str = "") -> str:
    """
    Merge N SHM blocks into one coherent cross-file view.
    Each source is placed under its own SCOPE header.
    Duplicate tokens are flagged but not resolved automatically.

    Args:
        labels:       List of squeeze labels to merge (minimum 2).
        output_label: Optional custom label for the merged result.
    """
    return run_merge(labels, output_label or None)


# ── SUMMARISE ─────────────────────────────────────────────────────────────────

@mcp.tool()
def shm_summarise(label_or_shm: str) -> str:
    """
    Generate a lossy 5-bullet executive summary from an SHM block or label.
    Plain English — no DSL tokens. Intended for Slack or email sharing.

    Args:
        label_or_shm: A library label or raw SHM block.
    """
    return run_summarise(label_or_shm)


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    mcp.run()
