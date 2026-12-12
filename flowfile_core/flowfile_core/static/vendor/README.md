# Vendored browser libraries

These are unmodified upstream builds, served by `routes/vendor.py` at `/vendor/<name>`
so the map nodes work without reaching a public CDN.

| file | source | license |
|---|---|---|
| `deck.gl.min.js` | `deck.gl@9.0.35/dist.min.js` | MIT |
| `maplibre-gl.js` | `maplibre-gl@4.7.1/dist/maplibre-gl.js` | BSD-3-Clause |
| `maplibre-gl.css` | `maplibre-gl@4.7.1/dist/maplibre-gl.css` | BSD-3-Clause |

Bump by replacing the file and updating the version in the name here and in the
CDN fallback lists of `custom_nodes/spatial/map_area.py` and
`map_preview_deckgl.py` (each node computes the `/vendor` URL itself, from
`document.baseURI`, and only falls back to those mirrors when the local copy is
missing — a downloaded artifact has no core to ask).
