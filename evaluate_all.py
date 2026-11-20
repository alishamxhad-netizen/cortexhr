"""Re-run every evaluation one last time (CX-20) and check that the reports still hold.

Every notebook re-trains or re-scores its models and writes its evidence (tables, charts, some model files) into
reports/ and models/. This script copies the repository into a temporary folder, runs every notebook there from top
to bottom, and compares each file a notebook wrote with the committed one:

  same     rewritten with the same contents: every number in that file still holds
  changed  rewritten with different contents: the first lines that differ are shown
  new      written, but not in the repository
  redrawn  a chart whose pixels differ: charts use the fonts each computer has, so they are not compared exactly;
           the numbers they draw are in the tables next to them, which are
  filled-in  a form a person completed after the notebook wrote it blank (the CX-07 friend test): kept as it is

Timings and the time of the run are not numbers to reproduce, so they are left out of the comparison (columns named
"...seconds" or "..._time" in CSV files, and date-times such as 2026-11-19T18:29:23+00:00).

Line endings are ignored (Windows writes CRLF, the repository keeps LF). Nothing in the repository changes.
The notebooks that compare with the answer keys need the vault, which is git-ignored: pass --vault with the folder
that holds the unlock_*.csv files. Without it those parts are skipped and their files are not checked.

    python evaluate_all.py --vault "C:/Users/me/Downloads/04_Validation_Vault" --save reports/cx20_evaluation_rerun.md
    python evaluate_all.py --only 13 16            # just two notebooks (about 4 minutes)
"""
from __future__ import annotations

import argparse
import csv
import difflib
import io
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHECKED = ("reports", "models")                        # where the notebooks write their evidence
BINARY = {".png", ".jpg", ".joblib", ".xlsx", ".pdf"}
IMAGES = {".png", ".jpg"}
RESULTS = ("same", "changed", "new", "redrawn", "filled-in")
FILLED_IN = {"reports/cx07_friend_test.md"}            # written blank by notebook 07, then completed by the friend
DATE_TIME = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(\.\d+)?([+-]\d{2}:\d{2}|Z| UTC)?")
COPY_IGNORE = shutil.ignore_patterns(".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".ipynb_checkpoints",
                                     "Claude outputs", "04_Validation_Vault", "*.zip")


def contents(path: Path) -> bytes:
    """A file's bytes, with Windows line endings turned into Unix ones for text files, and without the parts that
    change on every run: date-times, and CSV columns that hold timings."""
    data = path.read_bytes()
    if path.suffix.lower() in BINARY:
        return data
    text = DATE_TIME.sub("<time>", data.decode("utf-8", "replace").replace("\r\n", "\n"))
    if path.suffix.lower() == ".csv":
        rows = list(csv.reader(io.StringIO(text)))
        timing = {i for i, name in enumerate(rows[0] if rows else []) if name.endswith(("seconds", "_time"))}
        out = io.StringIO()
        csv.writer(out, lineterminator="\n").writerows([[v for i, v in enumerate(r) if i not in timing] for r in rows])
        text = out.getvalue()
    return text.encode("utf-8")


def snapshot(root: Path) -> dict[str, tuple[str, int]]:
    """Every file under reports/ and models/: relative path -> (md5 of its contents, modification time in ns)."""
    found = {}
    for folder in CHECKED:
        for path in sorted((root / folder).rglob("*")):
            if path.is_file():
                found[path.relative_to(root).as_posix()] = (hashlib.md5(contents(path)).hexdigest(),
                                                             path.stat().st_mtime_ns)
    return found


def picture_difference(committed: Path, rerun: Path) -> str:
    """How much a re-drawn chart differs: its size and the share of pixels that changed."""
    import numpy as np
    from PIL import Image
    old, new = (np.asarray(Image.open(p).convert("RGB")) for p in (committed, rerun))
    if old.shape != new.shape:
        return f"size {old.shape[1]}x{old.shape[0]} -> {new.shape[1]}x{new.shape[0]} pixels"
    return f"{np.any(old != new, axis=-1).mean():.1%} of pixels differ, same size"


def first_difference(committed: Path, rerun: Path, lines: int = 6) -> str:
    """The first few lines that differ, as a short unified diff (or a note for a binary file)."""
    if committed.suffix.lower() in BINARY:
        return f"binary file: {committed.stat().st_size:,} bytes committed, {rerun.stat().st_size:,} bytes now"
    old = contents(committed).decode("utf-8", "replace").splitlines()
    new = contents(rerun).decode("utf-8", "replace").splitlines()
    diff = [d for d in difflib.unified_diff(old, new, lineterm="", n=0) if not d.startswith(("---", "+++", "@@"))]
    return " | ".join(d[:160] for d in diff[:lines])


def kernel_for_this_python(folder: Path) -> str:
    """A Jupyter kernel that runs the notebooks with this very Python (the same packages as the tests)."""
    spec = folder / "kernels" / "cortexhr-rerun"
    spec.mkdir(parents=True)
    (spec / "kernel.json").write_text(json.dumps({
        "argv": [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"],
        "display_name": "CortexHR re-run", "language": "python"}))
    os.environ["JUPYTER_PATH"] = os.pathsep.join([str(folder), os.environ.get("JUPYTER_PATH", "")]).rstrip(os.pathsep)
    return "cortexhr-rerun"


def run_notebook(path: Path, kernel: str, timeout: int) -> tuple[float, str | None]:
    """Execute one notebook in its own folder, as a person would. Returns (seconds, error or None).
    The executed copy is thrown away: only the files it writes are kept and compared."""
    import nbformat
    from nbclient import NotebookClient

    notebook = nbformat.read(path, as_version=4)
    start = time.perf_counter()
    try:
        NotebookClient(notebook, timeout=timeout, kernel_name=kernel,
                       resources={"metadata": {"path": str(path.parent)}}).execute()
        return time.perf_counter() - start, None
    except Exception as err:                            # a failing cell: report it and carry on with the next notebook
        last = (str(err).strip().splitlines() or [""])[-1]
        return time.perf_counter() - start, f"{type(err).__name__}: {last[:200]}"


def compare(copy: Path, before: dict, after: dict) -> list[dict]:
    """Classify every file a notebook wrote (its modification time moved) against the committed repository."""
    results = []
    for rel, (md5, mtime) in after.items():
        if rel in before and before[rel][1] == mtime:            # no notebook wrote it
            continue
        committed = ROOT / rel
        if not committed.exists():
            results.append({"file": rel, "result": "new", "detail": ""})
        elif hashlib.md5(contents(committed)).hexdigest() == md5:
            results.append({"file": rel, "result": "same", "detail": ""})
        elif committed.suffix.lower() in IMAGES:
            results.append({"file": rel, "result": "redrawn", "detail": picture_difference(committed, copy / rel)})
        elif rel in FILLED_IN:
            results.append({"file": rel, "result": "filled-in", "detail": "the committed copy holds a person's answers"})
        else:
            results.append({"file": rel, "result": "changed", "detail": first_difference(committed, copy / rel)})
    return results


def markdown(runs: list[dict], files: list[dict], vault: bool) -> str:
    counts = {k: sum(f["result"] == k for f in files) for k in RESULTS}
    lines = [f"# CX-20 · Every evaluation re-run ({datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC)", "",
             f"`python evaluate_all.py{' --vault <vault>' if vault else ''}`: every notebook executed from top to bottom "
             "in a temporary copy of the repository, then every file it wrote compared with the committed one "
             "(line endings, timings and the time of the run left out).", "",
             f"**Result: {counts['same']} files rewritten with the same contents, {counts['changed']} changed, "
             f"{counts['new']} new, {counts['redrawn']} charts redrawn, {counts['filled-in']} filled-in form kept; "
             f"{sum(r['error'] is None for r in runs)} of {len(runs)} notebooks ran without an "
             f"error.** Python {sys.version.split()[0]}; vault {'used' if vault else 'not given: answer-key parts skipped'}.",
             "", "| Notebook | Time | Files written | Result |", "|---|---|---|---|"]
    for r in runs:
        mine = [f for f in files if f["notebook"] == r["notebook"]]
        verdict = r["error"] or ("all the same" if all(f["result"] == "same" for f in mine)
                                 else ", ".join(f"{sum(f['result'] == k for f in mine)} {k}" for k in RESULTS
                                                if any(f["result"] == k for f in mine)))
        lines.append(f"| `{r['notebook']}` | {r['seconds']:.0f} s | {len(mine)} | {verdict} |")
    lines += ["", "## Every file the notebooks wrote", "", "| File | Notebook | Result | First difference |", "|---|---|---|---|"]
    lines += [f"| `{f['file']}` | {f['notebook'][:2]} | {f['result']} | {f['detail'].replace('|', '/')} |" for f in files]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--vault", type=Path, help="folder with the unlock_*.csv answer keys (never committed)")
    parser.add_argument("--only", nargs="*", default=[], help="notebook numbers to run, e.g. 13 16 (default: all)")
    parser.add_argument("--save", type=Path, help="also write the results as a markdown file, e.g. reports/cx20_evaluation_rerun.md")
    parser.add_argument("--timeout", type=int, default=1800, help="seconds allowed per notebook cell")
    args = parser.parse_args(argv)

    notebooks = sorted(p.name for p in (ROOT / "notebooks").glob("[0-9]*.ipynb")
                       if not args.only or p.name.split("_")[0].lstrip("0") in {n.lstrip("0") for n in args.only})
    with tempfile.TemporaryDirectory(prefix="cortexhr_rerun_") as tmp:
        copy = Path(tmp) / "cortexhr"
        shutil.copytree(ROOT, copy, ignore=COPY_IGNORE)
        if args.vault:
            keys = sorted(args.vault.glob("unlock_*.csv"))
            if not keys:
                parser.error(f"no unlock_*.csv files in {args.vault}")
            (copy / "04_Validation_Vault").mkdir()
            for key in keys:
                shutil.copy2(key, copy / "04_Validation_Vault" / key.name)
        kernel = kernel_for_this_python(Path(tmp) / "jupyter")
        runs, files = [], []
        for name in notebooks:
            before = snapshot(copy)
            seconds, error = run_notebook(copy / "notebooks" / name, kernel, args.timeout)
            written = compare(copy, before, snapshot(copy))
            runs.append({"notebook": name, "seconds": seconds, "error": error})
            files += [f | {"notebook": name} for f in written]
            counts = {k: sum(f["result"] == k for f in written) for k in RESULTS}
            summary = error or ", ".join(f"{n} {k}" for k, n in counts.items() if n)
            print(f"{name:34s} {seconds:6.0f} s  {len(written):3d} files written  {summary}", flush=True)
    report = markdown(runs, files, bool(args.vault))
    print("\n" + next(line for line in report.splitlines() if line.startswith("**Result")))
    for f in files:
        if f["result"] != "same":
            print(f"  {f['result']:8s} {f['file']}  {f['detail'][:300]}")
    if args.save:
        (ROOT / args.save if not args.save.is_absolute() else args.save).write_text(report, encoding="utf-8")
        print(f"saved {args.save}")
    return 0 if all(r["error"] is None for r in runs) and not any(f["result"] == "changed" for f in files) else 1


if __name__ == "__main__":
    sys.exit(main())
