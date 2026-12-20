"""Compatibility imports for the original pilot scripts."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from research.metrics_visual import edits, pilot_reference, words
