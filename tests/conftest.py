"""Load Home Assistant Core's pytest fixtures."""

import importlib.util
from pathlib import Path
import sys

# The tests package is extended below with Home Assistant Core's tests package.
import tests  # noqa: TID251

_core_tests = Path(__file__).resolve().parents[2] / "tests"
if str(_core_tests) not in tests.__path__:
    tests.__path__.append(str(_core_tests))


def _load_and_export(module_name: str, file_path: Path) -> None:
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    for attr in dir(module):
        if not attr.startswith("__"):
            globals()[attr] = getattr(module, attr)


_load_and_export("tests._ha_core_root_conftest", _core_tests / "conftest.py")
_load_and_export(
    "tests.components._ha_core_components_conftest",
    _core_tests / "components" / "conftest.py",
)
