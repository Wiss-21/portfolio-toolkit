# portfolio-toolkit: Claude tools for starting and finishing a data project

Three Claude tools for the start and the end of a data project: auditing a new dataset, and checking and writing up a finished one. Publishing is where I kept making mistakes by hand.

| Tool | What it is |
|---|---|
| `server.py` (MCP server **portfolio-check**) | `list_projects`, `publish_scan(project)`, `check_numbers(project, text_file)` |
| `skill/case-study-writer/SKILL.md` (Claude **skill**) | turns a finished project into a checked README, a portfolio case study, a LinkedIn post and an interview talk track |
| `skill/dataset-audit/SKILL.md` (Claude **skill**) | a fixed first-pass audit of any new dataset before analysis: keys, duplicates, units, cross-checks, join coverage, licence, and what the data cannot answer |

## What the MCP server checks
- **`publish_scan`**: lists what Git would publish (using the real `.gitignore` rules, without touching your folder) and flags data files outside `outputs/`, files over 1 MB, possible secrets (reported masked), personal folder paths (a path starting with your Mac user folder), `.DS_Store`, a missing README, `.gitignore` or `requirements.txt`, and notebooks with error outputs or no saved outputs.
- **`check_numbers`**: finds numbers in a README that cannot be traced to the project's `outputs/*.json`, `outputs/*.csv` or the notebook's saved outputs. This catches wording that drifted from the analysis. An untraced number is not always wrong (inputs, dates), and a traced number can still be described wrongly, so it supports reading the claims and does not replace it.

## Why it is safe to run
Read-only. It only looks inside one root folder you give it, one level down (a project folder name, never a path), never runs project code, never uses the network, and the only program it starts is `git` with fixed arguments in a temporary repository. `selftest.py` tests all of this on a fake project (18 checks), including refusal of `../` and absolute paths.

## Install (Mac Terminal)
```
cd ~/Desktop/"Personal Projects"/portfolio-toolkit
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python selftest.py
.venv/bin/python add_to_claude_desktop.py ~/Desktop/"Personal Projects"
```
Then fully quit and reopen Claude Desktop and ask: "Run publish_scan and check_numbers on luxury-price-gaps."
Needs `git` on the machine (macOS has it).
