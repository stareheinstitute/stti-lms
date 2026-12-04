"""Guards for the removal of sales features (plan step 00.04). Grows with each
feature removed."""

import importlib.util
import pathlib

SRC_ROOT = pathlib.Path(__file__).resolve().parents[2]
PRODUCTION_FILES = [p for p in SRC_ROOT.rglob("*.py") if "tests" not in p.relative_to(SRC_ROOT).parts]


def test_the_marketing_sync_is_gone_from_the_backend():
    mentions = [
        path.name for path in PRODUCTION_FILES
        if any(marker in path.read_text(encoding="utf-8") for marker in ("services.marketing", "LOOPS_API_KEY", "loops.so"))
    ]

    assert mentions == []
    assert importlib.util.find_spec("src.services.marketing") is None


def test_app_imports_without_removed_models():
    import app

    assert not [route.path for route in app.app.routes if "loops" in getattr(route, "path", "")]
