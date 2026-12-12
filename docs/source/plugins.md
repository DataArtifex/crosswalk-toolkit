# Writing Plugins

`dartfx-crosswalk` discovers external specification readers, writers, and declarative YAML mappings at runtime via standard Python `importlib.metadata` entry points. This allows proprietary or domain-specific toolkits (such as `dartfx-socrata`, `dartfx-nada`, and `dartfx-dataverse`) to integrate with `CrosswalkEngine` without creating circular dependencies.

## 1. Implement `SpecReader` / `SpecWriter`

```python
from pathlib import Path
from typing import Any

from dartfx.crosswalk.base import SpecReader
from dartfx.crosswalk.ir.models import DescriptiveFacet, FairMetadataIR, IdentificationFacet


def get_my_spec_mapping_path() -> Path:
    return Path(__file__).parent / "data" / "my_spec_crosswalk.yaml"


class MySpecReader(SpecReader):
    spec_id = "my_spec"
    supported_versions = ("1.0",)

    def read(self, source: Any, **options: Any) -> FairMetadataIR:
        return FairMetadataIR(
            identification=IdentificationFacet(id=str(source["id"])),
            descriptive=DescriptiveFacet(title=str(source["title"])),
        )
```

## 2. Declare Entry Points in `pyproject.toml`

```toml
[project.entry-points."dartfx.crosswalk.readers"]
my_spec = "my_package.crosswalk:MySpecReader"

[project.entry-points."dartfx.crosswalk.writers"]
my_spec = "my_package.crosswalk:MySpecWriter"

[project.entry-points."dartfx.crosswalk.mappings"]
my_spec = "my_package.crosswalk:get_my_spec_mapping_path"
```

## 3. Use Automatically via `CrosswalkEngine`

Once installed in the same Python environment, `CrosswalkEngine(load_plugins=True)` (the default) automatically discovers `my_spec`:

```python
from dartfx.crosswalk import CrosswalkEngine

engine = CrosswalkEngine()
assert "my_spec" in engine.list_readers()
result = engine.convert(payload, "my_spec", "croissant@1.1")
```

See `dartfx-socrata` (`src/dartfx/socrata/crosswalk.py`), `dartfx-nada` (`src/dartfx/nada/crosswalk.py`), and `dartfx-dataverse` (`src/dartfx/dataverse/crosswalk.py`, `dataverse@6.0`) for complete production plugin examples.
