"""Read shapes from a map file into one row per shape.

Shapes come back as WKT text in longitude/latitude degrees (EPSG:4326), plus optional
longitude/latitude numeric columns so the coordinate nodes downstream can pick them up.
GDAL (pyogrio) does the reading, so nothing is downloaded at run time.
"""

import polars as pl

from flowfile import node_designer as nd


class SpatialReadSettings(nd.NodeSettings):
    source: nd.Section = nd.Section(
        title="文件",
        description=(
            "结果每行是一个图形及其属性，和普通表格一样。坐标会转换为普通经纬度，"
            "这样其他地图节点才能正确测量。"
        ),
        path=nd.FilePicker(
            label="文件路径",
            default="",
            placeholder="/data/districts.shp",
            file_types=[
                "shp",
                "geojson",
                "json",
                "parquet",
                "geoparquet",
                "fgb",
                "gpkg",
                "kml",
                "kmz",
            ],
        ),
        file_format=nd.SingleSelect(
            label="文件类型",
            options=[
                ("auto", "根据文件名自动判断"),
                ("shapefile", "Shapefile（.shp）"),
                ("geojson", "GeoJSON（.geojson / .json）"),
                ("geoparquet", "GeoParquet（.parquet）"),
                ("flatgeobuf", "FlatGeobuf（.fgb）"),
                ("gpkg", "GeoPackage（.gpkg）"),
                ("kml", "KML（.kml / .kmz）"),
            ],
            default="auto",
        ),
        geometry_column=nd.TextInput(label="几何列", default="geometry"),
        row_limit=nd.NumericInput(label="仅读取前 N 行（0 表示全部）", default=0.0, min_value=0.0),
        advanced=nd.ToggleSwitch(
            label="更多选项",
            default=False,
            description="多图层文件的图层名，以及文件未记录坐标系时要假定的坐标系。",
        ),
    )

    coordinates: nd.Section = nd.Section(
        title="经纬度列",
        description=(
            "同时把每个图形的经度和纬度写成两列，后面的经纬度类节点（坐标系转换、点位纠偏、"
            "五要素等）就能直接选到。面和线取中心点。"
        ),
        write=nd.ToggleSwitch(label="写出经纬度列", default=True),
        lon_column=nd.TextInput(label="经度列名", default="longitude"),
        lat_column=nd.TextInput(label="纬度列名", default="latitude"),
    )

    options: nd.Section = nd.Section(
        title="更多选项",
        description=(
            "多数文件自带坐标系，这里无需填写。「文件中的坐标系」仅在文件未记录时才使用，"
            "不会覆盖文件中已有的坐标系。"
        ),
        visible_when=nd.VisibleWhen(field="source.advanced"),
        layer=nd.TextInput(label="图层名称", default="", placeholder="districts"),
        assume_crs=nd.TextInput(label="文件中的坐标系", default="", placeholder="EPSG:28992"),
    )


class SpatialRead(nd.CustomNodeBase):
    node_name: str = "Spatial Read"
    node_category: str = "Spatial"
    node_icon: str = "geo_spatial_read.png"
    node_type: str = "input"
    title: str = "Read shapes from a map file"
    intro: str = (
        "把 Shapefile、GeoJSON、GeoParquet、FlatGeobuf、GeoPackage 或 KML 读成一张表，每个图形一行。"
        "用 GDAL 在本机直接读取，不需要联网；同时写出经度、纬度两列，供后面的经纬度节点使用。"
    )
    author: str = "edwardvaneechoud"
    version: str = "0.4.0"
    tags: list[str] = ["geospatial", "reader", "shapefile", "geojson", "gdal"]
    dependencies: list[str] = ["pyogrio>=0.10", "shapely>=2.0", "pyproj>=3.6"]
    number_of_inputs: int = 0
    number_of_outputs: int = 1
    example_inputs: list[dict[str, list]] = []
    example_settings: dict[str, dict] = {
        "source": {
            "path": "",
            "file_format": "auto",
            "geometry_column": "geometry",
            "row_limit": 0,
            "advanced": False,
        },
        "coordinates": {"write": True, "lon_column": "longitude", "lat_column": "latitude"},
        "options": {"layer": "", "assume_crs": ""},
    }
    settings_schema: SpatialReadSettings = SpatialReadSettings()

    def _read_table(self, path: str, layer: str, row_limit: int):
        """Open any GDAL-supported map file; returns its metadata and an Arrow table."""
        import pyogrio

        try:
            meta, table = pyogrio.read_arrow(
                path,
                layer=layer or None,
                max_features=row_limit or None,
            )
        except Exception as exc:
            raise RuntimeError(f"Could not open '{path}' as a map file: {exc}") from exc
        return meta, table

    def _geometry_column(self, meta: dict, table) -> str | None:
        """The WKB column GDAL handed back for the file's shapes."""
        import pyarrow as pa

        named = meta.get("geometry_name")
        if named and named in table.column_names:
            return named
        for candidate in ("geometry", "geom", "wkb_geometry", "the_geom", "shape"):
            if candidate in table.column_names:
                return candidate
        for name in table.column_names:
            kind = table.schema.field(name).type
            if pa.types.is_binary(kind) or pa.types.is_large_binary(kind):
                return name
        return None

    def _epsg(self, crs) -> int | None:
        if not crs:
            return None
        try:
            from pyproj import CRS

            code = CRS.from_user_input(crs).to_epsg()
            return code if code else None
        except Exception:
            return None

    def _to_wkt(self, blobs, source_crs):
        """WKB shapes to WKT text, re-projected to longitude/latitude degrees."""
        import numpy as np
        import shapely

        geoms = shapely.from_wkb(blobs)
        if self._epsg(source_crs) not in (None, 4326):
            from pyproj import Transformer

            transformer = Transformer.from_crs(source_crs, "EPSG:4326", always_xy=True)

            def to_degrees(coords):
                x, y = transformer.transform(coords[:, 0], coords[:, 1])
                return np.column_stack([x, y])

            geoms = shapely.transform(geoms, to_degrees)
        return shapely.to_wkt(geoms)

    def _lon_lat(self, wkts):
        """Each shape's longitude and latitude: a point as is, anything else its centre point."""
        import math

        import shapely

        points = shapely.centroid(shapely.from_wkt(wkts))
        lons = shapely.get_x(points)
        lats = shapely.get_y(points)

        def clean(values):
            return [None if v is None or math.isnan(v) else float(v) for v in values]

        return clean(lons), clean(lats)

    def _column_names(self):
        """The longitude/latitude column names, falling back to the defaults."""
        cfg = self.settings_schema.coordinates
        lon = (cfg.lon_column.value or "longitude").strip() or "longitude"
        lat = (cfg.lat_column.value or "latitude").strip() or "latitude"
        return cfg.write.value, lon, lat

    def _dry_run_sample(self) -> str:
        """A three-district GeoJSON to read when a dry run has no path, so the real read path still runs.

        Only the dry-run harness binds `flowfile_ctx`; a real run never does, so a blank path there
        stays an error rather than quietly reading sample data.
        """
        try:
            ctx = flowfile_ctx  # noqa: F821
        except NameError:
            return ""
        if not ctx.is_dry_run():
            return ""
        import json

        path = ctx.get_shared_location("spatial_read_sample.geojson")
        districts = [
            ("West", [[4.80, 52.33], [4.88, 52.37], [4.87, 52.43], [4.80, 52.43], [4.80, 52.33]]),
            ("Centrum", [[4.88, 52.37], [4.92, 52.38], [4.90, 52.35], [4.88, 52.34], [4.88, 52.37]]),
            ("Zuid", [[4.80, 52.33], [4.88, 52.34], [4.90, 52.35], [4.86, 52.31], [4.80, 52.31], [4.80, 52.33]]),
        ]
        payload = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"district": name},
                    "geometry": {"type": "Polygon", "coordinates": [ring]},
                }
                for name, ring in districts
            ],
        }
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle)
        return path

    def _settings(self) -> tuple[str, str, str, int, str]:
        import os

        cfg = self.settings_schema.source
        path = os.path.expanduser((cfg.path.value or "").strip()) or self._dry_run_sample()
        if not path:
            raise ValueError("'File path' is not set. Give the path to the map file.")
        if not os.path.exists(path):
            raise FileNotFoundError(f"No file found at '{path}'. Check 'File path' in the settings.")
        geometry_column = (cfg.geometry_column.value or "geometry").strip() or "geometry"
        row_limit = int(cfg.row_limit.value or 0)
        layer, assume = "", ""
        if cfg.advanced.value:
            layer = (self.settings_schema.options.layer.value or "").strip()
            assume = (self.settings_schema.options.assume_crs.value or "").strip()
        return path, geometry_column, layer, row_limit, assume

    def predict_output_schema(self, *inputs: pl.LazyFrame) -> pl.LazyFrame | None:
        """The columns this file yields, so downstream drawers list them before the first run."""
        try:
            path, geometry_column, layer, _row_limit, _assume = self._settings()
            meta, table = self._read_table(path, layer, 1)
        except Exception:
            return None
        source_geometry = self._geometry_column(meta, table)
        if not source_geometry:
            return None

        others = [name for name in table.column_names if name != source_geometry]
        schema: dict[str, pl.DataType] = dict(pl.from_arrow(table.select(others)).schema)
        write_coordinates, lon_name, lat_name = self._column_names()
        if write_coordinates:
            schema[lon_name] = pl.Float64
            schema[lat_name] = pl.Float64
        schema[geometry_column] = pl.Utf8
        try:
            return pl.LazyFrame(schema=schema)
        except Exception:
            return None

    def process(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        path, geometry_column, layer, row_limit, assume = self._settings()
        meta, table = self._read_table(path, layer, row_limit)

        source_geometry = self._geometry_column(meta, table)
        if not source_geometry:
            raise ValueError(
                f"'{path}' contains no shapes (no geometry column). Columns found: "
                + ", ".join(table.column_names)
            )
        if geometry_column in table.column_names and geometry_column != source_geometry:
            raise ValueError(
                f"The file already has a column named '{geometry_column}'; pick another name "
                "for 'Shape column'."
            )

        source_crs = meta.get("crs") or assume
        if not source_crs:
            raise ValueError(
                f"'{path}' does not record which coordinate system it uses. Turn on 'More options' "
                "and set 'Coordinates in the file are' to the system they are in - usually "
                "EPSG:4326 for latitude/longitude."
            )

        wkts = self._to_wkt(table.column(source_geometry).to_pylist(), source_crs)
        others = [name for name in table.column_names if name != source_geometry]
        frame = pl.from_arrow(table.select(others))

        write_coordinates, lon_name, lat_name = self._column_names()
        if write_coordinates:
            clash = [name for name in (lon_name, lat_name) if name in frame.columns]
            if clash:
                raise ValueError(
                    f"The file already has a column named '{clash[0]}'; pick another name for the "
                    "longitude/latitude columns, or turn 'Write longitude and latitude' off."
                )
            lons, lats = self._lon_lat(wkts)
            frame = frame.with_columns(
                pl.Series(lon_name, lons, dtype=pl.Float64),
                pl.Series(lat_name, lats, dtype=pl.Float64),
            )

        return frame.with_columns(
            pl.Series(geometry_column, [None if w is None else w for w in wkts], dtype=pl.Utf8)
        ).lazy()
