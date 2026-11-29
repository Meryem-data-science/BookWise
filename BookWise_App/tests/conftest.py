import os
from pathlib import Path
import sys
import tempfile

import pytest

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))

# Chaque session de tests écrit hors du dépôt et des profils réels.
_TEMP = tempfile.TemporaryDirectory(prefix="bookwise-tests-")
os.environ["BOOKWISE_DATA_DIR"] = _TEMP.name

from engine.loader import Resources
from engine.recommend import Engine


@pytest.fixture(scope="session")
def engine():
    return Engine(Resources())
