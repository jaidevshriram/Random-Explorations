"""Import every generator module so they register themselves."""
import importlib
import pkgutil

from .common import REGISTRY  # noqa: F401

for _m in pkgutil.iter_modules(__path__):
    if _m.name != "common":
        try:
            importlib.import_module(f"{__name__}.{_m.name}")
        except Exception as _ex:  # keep other generators usable while one is broken
            import sys
            print(f"[pptart.gen] skipping {_m.name}: {_ex!r}", file=sys.stderr)
