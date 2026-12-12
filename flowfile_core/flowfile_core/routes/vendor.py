"""Serve the browser libraries the map nodes draw with, from this process.

The map nodes used to pull deck.gl and MapLibre from a public CDN. On an
air-gapped install those hosts are unreachable, and the node rendered an error
instead of a map. The files are shipped in the wheel (`static/vendor/`) and served
here, so the artifact loads its dependency over the same connection it was opened
with.

The CDN list stays in the nodes as a fallback: an artifact downloaded to disk and
opened from `file://` has no core to ask.
"""

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

router = APIRouter()

VENDOR_DIR = Path(__file__).resolve().parent.parent / "static" / "vendor"

# Only these names are served: a path segment from the URL never reaches the
# filesystem, so `/vendor/..%2f..%2f.env` cannot escape the directory.
ALLOWED = {
    "deck.gl.min.js": "text/javascript; charset=utf-8",
    "maplibre-gl.js": "text/javascript; charset=utf-8",
    "maplibre-gl.css": "text/css; charset=utf-8",
}


@router.get("/vendor/{name}", summary="Serve a vendored browser library")
def get_vendor_file(name: str):
    media_type = ALLOWED.get(name)
    if media_type is None:
        raise HTTPException(404, "Unknown vendor file")
    path = VENDOR_DIR / name
    if not path.is_file():
        # A wheel built without the package-data entry, not a bad request: say
        # which file is missing so the fix is obvious.
        raise HTTPException(404, f"Vendored file '{name}' is missing from this build")
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "public, max-age=604800"})
