"""Build the zip to upload to the Chrome Web Store: only the extension files, manifest.json at the zip root."""

import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXT = ROOT / "extension"


def build(out_dir: Path) -> Path:
    manifest = json.loads((EXT / "manifest.json").read_text())
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"ma-ytmusic-login-extension-{manifest['version']}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(EXT.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                zf.write(path, path.relative_to(EXT).as_posix())
    return out


if __name__ == "__main__":
    print(build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist"))
