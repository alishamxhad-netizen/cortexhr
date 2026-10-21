"""Project paths, resolved from this file so code works from the repo root, notebooks/ or tests/."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "03_Data" / "csv"
REPORTS_DIR = ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"


def load_sheet(name: str) -> pd.DataFrame:
    """Read one sheet of the CortexHR workbook from its CSV copy, e.g. load_sheet("attrition_dataset")."""
    path = DATA_DIR / f"{name}.csv"
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Copy 03_Data/ from the kit into the repository root.")
    return pd.read_csv(path)
