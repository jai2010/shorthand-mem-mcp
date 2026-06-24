"""
shorthand-mem installer — registers the MCP server with Claude.
Run once: python install.py

Writes to ~/.claude/claude_desktop_config.json (Claude Desktop)
and ~/.config/claude/mcp.json (Claude CLI / Claude Code).
"""

import json
import sys
import os
from pathlib import Path

SERVER_NAME = "shorthand-mem"
SERVER_CMD  = [sys.executable, "-m", "server.main"]
SERVER_DIR  = str(Path(__file__).parent.resolve())

MCP_ENTRY = {
    "command": SERVER_CMD[0],
    "args":    SERVER_CMD[1:],
    "cwd":     SERVER_DIR,
    "env": {
        "ANTHROPIC_API_KEY": os.environ.get("ANTHROPIC_API_KEY", ""),
    },
}

TARGETS = [
    Path.home() / ".claude"  / "claude_desktop_config.json",   # Claude Desktop
    Path.home() / ".config"  / "claude" / "mcp.json",          # Claude CLI / Code
]


def install():
    print(f"\n🗜️  shorthand-mem MCP installer\n")

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("⚠️  ANTHROPIC_API_KEY is not set in your environment.")
        print("   The server will fail to call Haiku/Sonnet/Opus.")
        print("   Set it with: export ANTHROPIC_API_KEY=sk-ant-...\n")

    installed_to = []

    for config_path in TARGETS:
        config_path.parent.mkdir(parents=True, exist_ok=True)

        # Load existing config or start fresh
        if config_path.exists():
            with open(config_path) as f:
                try:
                    config = json.load(f)
                except json.JSONDecodeError:
                    config = {}
        else:
            config = {}

        config.setdefault("mcpServers", {})[SERVER_NAME] = MCP_ENTRY

        with open(config_path, "w") as f:
            json.dump(config, f, indent=2)

        installed_to.append(config_path)
        print(f"  ✅ Registered in {config_path}")

    if not installed_to:
        print("  ❌ No Claude config paths found. Register manually:")
        print(f'  Add to your Claude MCP config:\n\n{json.dumps({SERVER_NAME: MCP_ENTRY}, indent=2)}')
        return

    print(f"\n✅ shorthand-mem MCP server registered.")
    print("   Restart Claude Desktop / Claude Code to activate.")
    print("\n   Commands available in Claude after activation:")
    print("   SQUEEZE  EXPAND  LIST SQUEEZES  RECALL  SEARCH  DIFF  MERGE  SUMMARISE\n")


def uninstall():
    print(f"\n🗜️  shorthand-mem MCP uninstaller\n")
    for config_path in TARGETS:
        if not config_path.exists():
            continue
        with open(config_path) as f:
            config = json.load(f)
        if SERVER_NAME in config.get("mcpServers", {}):
            del config["mcpServers"][SERVER_NAME]
            with open(config_path, "w") as f:
                json.dump(config, f, indent=2)
            print(f"  ✅ Removed from {config_path}")
    print("  Done.\n")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "uninstall":
        uninstall()
    else:
        install()
