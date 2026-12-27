import json
import zipfile
from pathlib import Path

from scripts.package_extension import build

EXT = Path(__file__).resolve().parent.parent / "extension"


def test_zip_has_manifest_at_root_and_everything_the_manifest_names(tmp_path):
    out = build(tmp_path)
    names = set(zipfile.ZipFile(out).namelist())
    m = json.loads((EXT / "manifest.json").read_text())
    assert "manifest.json" in names and out.name.endswith(f"-{m['version']}.zip")
    needed = {m["background"]["service_worker"], m["action"]["default_popup"], *m["icons"].values(),
              *m["action"]["default_icon"].values()}
    assert needed <= names, needed - names
    assert "popup.js" in names


def test_store_limits(tmp_path):
    from PIL import Image
    m = json.loads((EXT / "manifest.json").read_text())
    assert len(m["description"]) <= 132 and len(m["name"]) <= 75
    assert Image.open(EXT / "icons/icon128.png").size == (128, 128)
    assert build(tmp_path).stat().st_size < 1_000_000
