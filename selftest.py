"""Checks the server on a throw-away fake project (nothing of yours is touched).
    .venv/bin/python selftest.py
"""
import json, os, sys, tempfile
from pathlib import Path

root = Path(tempfile.mkdtemp())
os.environ["PORTFOLIO_ROOT"] = str(root)
sys.argv = ["server.py", str(root)]
import server

fails = 0
def check(name, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + name)
    fails += 0 if ok else 1
def raises(fn, *a, **k):
    try:
        fn(*a, **k)
    except ValueError:
        return True
    except Exception:
        return False
    return False

p = root / "demo"; (p / "outputs").mkdir(parents=True); (p / "data/raw").mkdir(parents=True); (p / "notebooks").mkdir()
(p / ".gitignore").write_text("data/raw/\n")
(p / "data/raw/big.csv").write_text("a,b\n1,2\n")                       # ignored on purpose: must NOT be flagged
(p / "data").joinpath("leaked.csv").write_text("a,b\n1,2\n")             # not ignored: must be flagged
# built from pieces so that scanning this very repository does not flag the test fixture itself
fake_key = "API" + "_KEY" + ' = "' + "abcd1234" + "efgh5678ijkl" + '"\n'
fake_path = 'root = "/Us' + 'ers/someone/Desktop/x"\n'
(p / "config.py").write_text(fake_key + fake_path)
(p / "outputs/results.json").write_text(json.dumps({"rate": 0.4412, "n": 3403, "gap": {"hk": 0.2087}}))
(p / "README.md").write_text("Hong Kong is 44% above, n = 3,403 items, gap 20.9%.\nA made-up claim: 57.3% of items.\n")
nb = {"cells": [{"cell_type": "code", "source": ["1/0"], "outputs": [{"output_type": "error", "ename": "ZeroDivisionError", "evalue": "x", "traceback": []}]}], "metadata": {}, "nbformat": 4, "nbformat_minor": 5}
(p / "notebooks/n.ipynb").write_text(json.dumps(nb))

r = server.publish_scan("demo")
where = " ".join(f["where"] + " " + f["issue"] for f in r["findings"])
check("verdict is 'fix first'", r["verdict"] == "fix first")
check("gitignored raw data is not listed", "data/raw/big.csv" not in r["file_list"])
check("unignored data file is flagged", "data/leaked.csv" in where)
check("secret is flagged and masked", "possible secret" in where and "abcd1234efgh5678ijkl" not in where)
check("personal path is flagged", "personal folder path" in where)
check("notebook error is flagged", "error output" in where)
check("missing requirements.txt noticed", "requirements.txt" in where)

n = server.check_numbers("demo")
bad = [u["number"] for u in n["unsupported"]]
check("supported numbers pass (44%, 3,403, 20.9%)", not ({"44%", "3,403", "20.9%"} & set(bad)))
check("invented number is caught (57.3%)", "57.3%" in bad)

for bad_name in ["../demo", "/etc", "a/b", ".hidden", "", "nope"]:
    check(f"rejects project name {bad_name!r}", raises(server.publish_scan, bad_name))
for bad_file in ["../../etc/passwd", "/etc/passwd", "missing.md"]:
    check(f"rejects file {bad_file!r}", raises(server.check_numbers, "demo", bad_file))
print("All checks passed." if not fails else f"{fails} check(s) failed.")
sys.exit(1 if fails else 0)
