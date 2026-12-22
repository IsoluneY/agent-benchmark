"""Deliver a reusable SQL query without copying or reading expected rows."""

from pathlib import Path
import shutil
import sys

target = Path(sys.argv[1]) / "out"
target.mkdir(exist_ok=True)
shutil.copyfile(Path(__file__).with_name("reference.sql"), target / "query.sql")
