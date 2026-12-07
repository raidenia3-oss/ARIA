import logging
import os
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
ARIA_APP = ROOT / "ARIA_APP"

for path in (ROOT, ARIA_APP):
    text = str(path)
    if text in sys.path:
        sys.path.remove(text)

sys.path.insert(0, str(ARIA_APP))
sys.path.insert(1, str(ROOT))

_TEST_AUDIT_LOG = ROOT / "data" / "pytest_audit.log"
_TEST_AUDIT_LOG.parent.mkdir(parents=True, exist_ok=True)
_TEST_AUDIT_LOG.unlink(missing_ok=True)
os.environ["ARIA_AUDIT_LOG"] = str(_TEST_AUDIT_LOG)


@pytest.fixture(autouse=True)
def _isolated_test_audit_log():
    _TEST_AUDIT_LOG.unlink(missing_ok=True)
    yield
    _TEST_AUDIT_LOG.unlink(missing_ok=True)


# Shim de test: el archivo activo no contiene aria_version.py, pero
# ARIA_APP/__init__.py intenta importarlo al reconocer el paquete.
if "aria_version" not in sys.modules:
    aria_version = types.ModuleType("aria_version")
    aria_version.ARIA_NAME = "AURA OS"
    aria_version.ARIA_CHANNEL = "stable"
    sys.modules["aria_version"] = aria_version

# Evita ruido de cierre de httpx/huggingface_hub que puede ocultar el resumen.
_NOISY_EXIT_LOGGERS = ("httpx", "httpcore", "huggingface_hub")


def pytest_unconfigure(config) -> None:
    try:
        for name in _NOISY_EXIT_LOGGERS:
            logger = logging.getLogger(name)
            logger.handlers = []
            logger.propagate = False
            logger.disabled = True
        logging.raiseExceptions = False
    except Exception:
        pass
