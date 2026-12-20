"""Add portfolio-check to Claude Desktop (makes a backup of your config first).

    .venv/bin/python add_to_claude_desktop.py "<folder that holds your project folders>"
    e.g. .venv/bin/python add_to_claude_desktop.py "$HOME/Desktop/Personal Projects"
Then fully quit and reopen Claude Desktop. Optional: --config <path> edits a different config file (used for testing).
"""
import json, pathlib, shutil, sys, time

args = sys.argv[1:]
config = pathlib.Path.home() / "Library/Application Support/Claude/claude_desktop_config.json"
if "--config" in args:
    i = args.index("--config"); config = pathlib.Path(args[i + 1]); del args[i:i + 2]
if len(args) != 1:
    sys.exit(__doc__)
root = pathlib.Path(args[0]).expanduser().resolve()
if not root.is_dir():
    sys.exit(f"Folder not found: {root}")
here = pathlib.Path(__file__).resolve().parent
cfg = json.loads(config.read_text()) if config.exists() else {}
if config.exists():
    backup = config.with_name(config.name + f".backup-{int(time.time())}")
    shutil.copy(config, backup); print("Backup saved:", backup)
cfg.setdefault("mcpServers", {})["portfolio-check"] = {"command": sys.executable, "args": [str(here / "server.py"), str(root)]}
config.parent.mkdir(parents=True, exist_ok=True)
config.write_text(json.dumps(cfg, indent=2))
print(f"Added 'portfolio-check' for {root}\nUsing Python: {sys.executable}\nNow fully quit and reopen Claude Desktop.")
