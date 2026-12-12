"""The /vendor route that serves the map nodes' browser libraries.

The files ship in the wheel and the PyInstaller bundle (`static/vendor/`), so an
air-gapped install never reaches for a public CDN. What matters here: the route
needs no token (a `<script src>` cannot carry one), the three files are actually
in the build, and a name outside the allowlist never touches the filesystem.
"""

import pytest
from fastapi.testclient import TestClient

from flowfile_core import main
from flowfile_core.routes import vendor

VENDOR_FILES = {
    "deck.gl.min.js": "javascript",
    "maplibre-gl.js": "javascript",
    "maplibre-gl.css": "text/css",
}


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(main.app)


@pytest.mark.parametrize("name,media_type", VENDOR_FILES.items())
def test_serves_each_library_without_a_token(client: TestClient, name: str, media_type: str) -> None:
    response = client.get(f"/vendor/{name}")

    assert response.status_code == 200
    assert media_type in response.headers["content-type"]
    assert len(response.content) > 10_000  # a real build, not a stub or an error page
    # A week of caching is what keeps the map opening instantly on every artifact.
    assert "max-age" in response.headers.get("cache-control", "")


def test_unknown_name_is_a_404(client: TestClient) -> None:
    assert client.get("/vendor/nope.js").status_code == 404


@pytest.mark.parametrize("name", ["..%2f..%2f.env", "..%2fmain.py", "%2e%2e"])
def test_path_traversal_never_reaches_the_filesystem(client: TestClient, name: str) -> None:
    """The allowlist is checked before any path is built, so a traversal is just an unknown name."""
    assert client.get(f"/vendor/{name}").status_code == 404


def test_allowlist_matches_what_the_nodes_ask_for() -> None:
    """The node templates build their URLs from these exact names."""
    assert set(vendor.ALLOWED) == set(VENDOR_FILES)


def test_vendor_dir_ships_with_the_package() -> None:
    """A wheel built without the package-data entry would 404 every library at run time."""
    assert vendor.VENDOR_DIR.is_dir()
    missing = [name for name in vendor.ALLOWED if not (vendor.VENDOR_DIR / name).is_file()]
    assert missing == []
