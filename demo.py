"""Launch the application using the configured MongoDB."""
import os
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
import main
