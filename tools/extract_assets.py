#!/usr/bin/env python3
"""Lossless, reversible extraction of embedded assets from the original game."""
import base64, hashlib, json, re, shutil, sys
from pathlib import Path

source, target = map(Path, sys.argv[1:3])
original = (source / "index.html").read_bytes()
target.mkdir(parents=True, exist_ok=True)
shutil.copytree(source / "assets", target / "assets", dirs_exist_ok=True)
for name in (".nojekyll", "README.md"):
    shutil.copy2(source / name, target / name)
asset_dir = target / "assets" / "game"
asset_dir.mkdir(exist_ok=True)
pattern = re.compile(rb"data:(font/woff2|image/(?:webp|svg\+xml));base64,([A-Za-z0-9+/=]+)")
ext = {b"font/woff2": "woff2", b"image/webp": "webp", b"image/svg+xml": "svg"}
reverse = {}
def extract(m):
    kind, encoded = m.groups()
    binary = base64.b64decode(encoded, validate=True)
    # Keep noncanonical encodings inline rather than alter the original bytes.
    assert base64.b64encode(binary) == encoded
    digest = hashlib.sha256(binary).hexdigest()
    path = f"assets/game/{digest}.{ext[kind]}"
    dest = target / path
    if dest.exists():
        assert dest.read_bytes() == binary
    else:
        dest.write_bytes(binary)
    assert dest.read_bytes() == binary
    reverse[path.encode()] = m.group()
    return path.encode()
optimized = pattern.sub(extract, original)
restored = re.sub(rb"assets/game/[0-9a-f]{64}\.(?:woff2|webp|svg)", lambda m: reverse[m.group()], optimized)
assert restored == original, "Non-asset game code or original asset bytes changed"
assert len(optimized) < len(original) * .1
(target / "index.html").write_bytes(optimized)
report = {"original_html_bytes": len(original), "optimized_html_bytes": len(optimized),
          "unique_assets": len(reverse), "asset_references": len(pattern.findall(original)),
          "asset_bytes": sum(p.stat().st_size for p in asset_dir.iterdir()),
          "exact_round_trip": restored == original}
print(json.dumps(report, indent=2))
(target / "optimization-report.json").write_text(json.dumps(report, indent=2) + "\n")
