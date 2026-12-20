"""portfolio-check: an MCP server that checks a data project before it is published.

Two jobs, both read-only:
  publish_scan  - what Git would publish from a project folder, and what should not go public
                  (raw data, big files, secrets, personal paths, missing README/requirements, notebooks with errors).
  check_numbers - which numbers in a README (or any text file) cannot be found in the project's own results
                  (results.json, output CSVs, notebook outputs), so wording cannot drift from the analysis.

Safety: it only reads inside ONE root folder you give it (argv[1] or PORTFOLIO_ROOT), only looks one level down
(a project folder name, never a path), never runs project code, never touches the network, and the only program
it starts is git with fixed arguments in a temporary repository, so your folders are not modified.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from mcp.server.fastmcp import FastMCP

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("PORTFOLIO_ROOT", "")).expanduser()
MAX_READ = 5_000_000
BIG_FILE = 1_000_000
DATA_EXT = {".csv", ".tsv", ".parquet", ".xlsx", ".xls", ".db", ".sqlite", ".sqlite3", ".zip", ".gz", ".feather", ".pkl", ".h5"}
SECRET_PATTERNS = {
    "AWS access key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "private key block": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "GitHub token": re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),
    "API-style secret (sk-...)": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    "key/token/password assignment": re.compile(r"(?i)\b(api[_-]?key|secret|token|password)\b\s*[:=]\s*['\"][^'\"\s]{8,}['\"]"),
}
HOME_PATH = re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+/")
TEXT_EXT = {".py", ".md", ".txt", ".json", ".yml", ".yaml", ".toml", ".cfg", ".ini", ".html", ".js", ".css", ".sql", ".ipynb", ".csv", ".tsv", ".env", ""}

mcp = FastMCP("portfolio-check")


def _project(name: str) -> Path:
    if not ROOT or not ROOT.is_dir():
        raise ValueError("The server was started without a valid root folder.")
    n = str(name).strip()
    if not n or "/" in n or "\\" in n or n.startswith(".") or "\x00" in n:
        raise ValueError("Give a project folder name only (for example 'luxury-price-gaps'), not a path.")
    p = (ROOT / n).resolve()
    if p.parent != ROOT.resolve() or not p.is_dir():
        raise ValueError(f"No project folder named {n!r} directly inside the root.")
    return p


def _file(project: Path, rel: str) -> Path:
    r = str(rel).strip()
    if not r or r.startswith("/") or ".." in Path(r).parts or "\x00" in r:
        raise ValueError("Give a file path inside the project, such as README.md or outputs/results.json.")
    f = (project / r).resolve()
    if project.resolve() not in f.parents or not f.is_file():
        raise ValueError(f"No file {r!r} inside the project.")
    if f.stat().st_size > MAX_READ:
        raise ValueError("File is larger than 5 MB.")
    return f


def _would_be_published(folder: Path) -> list:
    """Files Git would add (respecting .gitignore) without touching the folder: uses a throw-away repository."""
    env = {"PATH": os.environ.get("PATH", ""), "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
    with tempfile.TemporaryDirectory() as gd:
        try:
            subprocess.run(["git", "init", "--bare", "-q", gd], check=True, env=env, capture_output=True, timeout=20)
            out = subprocess.run(["git", f"--git-dir={gd}", f"--work-tree={folder}", "ls-files", "-o", "--exclude-standard", "-z"],
                                 check=True, env=env, capture_output=True, timeout=60, cwd=str(folder)).stdout
        except FileNotFoundError:
            raise RuntimeError("git is not installed or not on PATH.")
        except subprocess.SubprocessError as e:
            raise RuntimeError(f"git failed: {e}")
    return sorted(p for p in out.decode("utf-8", "replace").split("\0") if p)


def _read_text(p: Path):
    try:
        if p.stat().st_size > BIG_FILE * 3:
            return None
        return p.read_text(encoding="utf-8", errors="strict")
    except Exception:
        return None


@mcp.tool()
def list_projects() -> list:
    """List project folders directly inside the root, with whether each has a README, a .gitignore and a notebook."""
    if not ROOT.is_dir():
        raise ValueError("The server was started without a valid root folder.")
    rows = []
    for d in sorted(ROOT.iterdir()):
        if d.is_dir() and not d.name.startswith("."):
            rows.append({"project": d.name, "readme": (d / "README.md").exists(), "gitignore": (d / ".gitignore").exists(),
                         "notebooks": len(list(d.glob("notebooks/*.ipynb"))) + len(list(d.glob("*.ipynb")))})
    return rows


@mcp.tool()
def publish_scan(project: str) -> dict:
    """Scan one project folder for what Git would publish and flag what should not go public.

    Findings are 'fix' (do not publish until resolved) or 'check' (look at it). Secrets are reported masked, never in full."""
    folder = _project(project)
    files = _would_be_published(folder)
    findings, total = [], 0
    names = {Path(f).name for f in files}
    for rel in files:
        p = folder / rel
        try:
            size = p.stat().st_size
        except OSError:
            continue
        total += size
        ext = p.suffix.lower()
        if p.name == ".DS_Store":
            findings.append(("check", rel, "macOS .DS_Store file would be published"))
        if ext in DATA_EXT and not rel.startswith(("outputs/", "output/")):
            findings.append(("fix", rel, f"data file ({size:,} bytes) outside outputs/: raw data may be restricted or too large to publish"))
        elif ext in DATA_EXT and size > BIG_FILE:
            findings.append(("fix", rel, f"large data file in outputs ({size:,} bytes)"))
        elif size > BIG_FILE:
            findings.append(("check", rel, f"large file ({size:,} bytes)"))
        if ext in TEXT_EXT or p.name in {"Dockerfile", "Makefile"}:
            text = _read_text(p)
            if text is None:
                continue
            for i, line in enumerate(text.splitlines(), 1):
                for label, pat in SECRET_PATTERNS.items():
                    m = pat.search(line)
                    if m:
                        s = m.group(0)
                        findings.append(("fix", f"{rel}:{i}", f"possible secret ({label}): {s[:4]}...{s[-2:]} (masked)"))
                if ext != ".ipynb" or "/Users/" in line or "/home/" in line:
                    hp = HOME_PATH.search(line)
                    if hp:
                        findings.append(("check", f"{rel}:{i}", f"personal folder path '{hp.group(0)}' appears in the file"))
                        break
            if ext == ".ipynb":
                try:
                    nb = json.loads(text)
                except ValueError:
                    findings.append(("fix", rel, "notebook is not valid JSON")); continue
                code = [c for c in nb.get("cells", []) if c.get("cell_type") == "code" and "".join(c.get("source", [])).strip()]
                errs = sum(1 for c in code for o in c.get("outputs", []) if o.get("output_type") == "error")
                empty = sum(1 for c in code if not c.get("outputs"))
                if errs:
                    findings.append(("fix", rel, f"{errs} cell(s) show an error output"))
                if code and empty == len(code):
                    findings.append(("fix", rel, "notebook has no saved outputs (readers on GitHub will see nothing)"))
    for needed, level in (("README.md", "fix"), (".gitignore", "fix"), ("requirements.txt", "check")):
        if needed not in files:
            findings.append((level, needed, "missing"))
    order = {"fix": 0, "check": 1}
    findings.sort(key=lambda f: (order[f[0]], f[1]))
    fixes = sum(1 for f in findings if f[0] == "fix")
    return {"project": folder.name, "files_that_would_be_published": len(files), "total_bytes": total,
            "verdict": "fix first" if fixes else "no blocking findings", "findings": [{"level": a, "where": b, "issue": c} for a, b, c in findings][:100],
            "file_list": files[:200]}


NUM = re.compile(r"(?<![\w.])[-+]?\d{1,3}(?:,\d{3})+(?:\.\d+)?%?|(?<![\w.])[-+]?\d+(?:\.\d+)?%?")


def _numbers_in_text(text: str):
    """(number, decimals, is_percent, line, snippet) for numbers worth checking in prose."""
    out, in_code = [], False
    for ln, line in enumerate(text.splitlines(), 1):
        if line.strip().startswith("```"):
            in_code = not in_code; continue
        if in_code or line.lstrip().startswith("|---"):
            continue
        clean = re.sub(r"https?://\S+|`[^`]*`|\(outputs/[^)]*\)|\([^)]*\.(?:png|csv|json|ipynb)\)", " ", line)
        clean = re.sub(r"\b(19|20)\d{2}-\d{2}-\d{2}\b", " ", clean)
        for m in NUM.finditer(clean):
            raw = m.group(0)
            s = raw.replace(",", "").lstrip("+")
            pct = s.endswith("%")
            s = s.rstrip("%")
            try:
                val = float(s)
            except ValueError:
                continue
            dec = len(s.split(".")[1]) if "." in s else 0
            if dec == 0 and abs(val) <= 10 and not pct:
                continue                     # small whole numbers (counts of things in sentences) are not checked
            if dec == 0 and 1900 <= val <= 2100 and not pct:
                continue                     # years
            out.append((val, dec, pct, ln, raw, line.strip()[:160]))
    return out


def _leaves(x, acc):
    if isinstance(x, bool):
        return
    if isinstance(x, (int, float)):
        if x == x and abs(x) != float("inf"):
            acc.append(float(x))
    elif isinstance(x, dict):
        for v in x.values():
            _leaves(v, acc)
    elif isinstance(x, (list, tuple)):
        for v in x:
            _leaves(v, acc)


def _pool(project: Path) -> list:
    acc = []
    for f in list(project.glob("outputs/*.json")) + list(project.glob("*.json")):
        t = _read_text(f)
        if t:
            try:
                _leaves(json.loads(t), acc)
            except ValueError:
                pass
    for f in project.glob("outputs/*.csv"):
        t = _read_text(f)
        if t:
            for tok in re.findall(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", t):
                try:
                    acc.append(float(tok))
                except ValueError:
                    pass
    for f in list(project.glob("notebooks/*.ipynb")) + list(project.glob("*.ipynb")):
        t = _read_text(f)
        if not t:
            continue
        try:
            nb = json.loads(t)
        except ValueError:
            continue
        for c in nb.get("cells", []):
            for o in c.get("outputs", []):
                txt = "".join(o.get("text", [])) if "text" in o else "".join(o.get("data", {}).get("text/plain", [])) + "".join(o.get("data", {}).get("text/markdown", []))
                for tok in NUM.findall(txt):
                    try:
                        acc.append(float(tok.replace(",", "").lstrip("+").rstrip("%")))
                    except ValueError:
                        pass
    return acc


def _rounded(v: float, dec: int) -> set:
    d = Decimal(repr(abs(v)))
    return {float(round(d, dec)), float(d.quantize(Decimal(1).scaleb(-dec), rounding=ROUND_HALF_UP))}


def _supported_sets(pool: list, dec: int, pct: bool) -> set:
    out = set()
    for v in pool:
        for w in ((v, v * 100) if pct else (v, v * 100, v / 100)):
            out |= _rounded(w, dec)
    return out


@mcp.tool()
def check_numbers(project: str, text_file: str = "README.md") -> dict:
    """List numbers in a text file (README by default) that cannot be found in the project's own results.

    The results pool is outputs/*.json, outputs/*.csv and the saved outputs of notebooks. A number counts as supported if some
    result rounds to it (percentages also match the fraction times 100; the sign is ignored). Small whole numbers (10 or less)
    and years are skipped. An unsupported number is not necessarily wrong (it can be an input such as a rate, a date or a derived
    figure), but each one should be traceable. A supported number can still be described wrongly, so this does not replace
    reading the claims."""
    proj = _project(project)
    f = _file(proj, text_file)
    text = _read_text(f)
    if text is None:
        raise ValueError("Could not read that file as text.")
    pool = _pool(proj)
    if not pool:
        raise ValueError("No results found: expected outputs/*.json, outputs/*.csv or a notebook with saved outputs.")
    sets, unsupported, checked = {}, [], 0
    for val, dec, pct, ln, raw, snip in _numbers_in_text(text):
        checked += 1
        key = (dec, pct)
        if key not in sets:
            sets[key] = _supported_sets(pool, dec, pct)
        if abs(val) not in sets[key]:
            unsupported.append({"line": ln, "number": raw, "context": snip})
    return {"project": proj.name, "file": text_file, "numbers_checked": checked, "pool_size": len(pool),
            "unsupported_count": len(unsupported), "unsupported": unsupported[:60],
            "note": "Unsupported = not found among the project's results. Inspect each: inputs, dates and derived figures can be legitimate."}


if __name__ == "__main__":
    mcp.run()
