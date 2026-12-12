"""Coordinate system conversion between WGS84, GCJ-02 and BD-09."""

import math

import polars as pl

from flowfile import node_designer as nd

_A = 6378245.0
_EE = 0.00669342162296594323
_X_PI = math.pi * 3000.0 / 180.0


def _out_of_china(lon: float, lat: float) -> bool:
    return not (73.66 < lon < 135.05 and 3.86 < lat < 53.55)


def _transform_lat(x: float, y: float) -> float:
    ret = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * math.sqrt(abs(x))
    ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
    ret += (20.0 * math.sin(y * math.pi) + 40.0 * math.sin(y / 3.0 * math.pi)) * 2.0 / 3.0
    ret += (160.0 * math.sin(y / 12.0 * math.pi) + 320 * math.sin(y * math.pi / 30.0)) * 2.0 / 3.0
    return ret


def _transform_lon(x: float, y: float) -> float:
    ret = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * math.sqrt(abs(x))
    ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
    ret += (20.0 * math.sin(x * math.pi) + 40.0 * math.sin(x / 3.0 * math.pi)) * 2.0 / 3.0
    ret += (150.0 * math.sin(x / 12.0 * math.pi) + 300.0 * math.sin(x / 30.0 * math.pi)) * 2.0 / 3.0
    return ret


def wgs84_to_gcj02(lon: float, lat: float) -> tuple[float, float]:
    if _out_of_china(lon, lat):
        return lon, lat
    dlat = _transform_lat(lon - 105.0, lat - 35.0)
    dlon = _transform_lon(lon - 105.0, lat - 35.0)
    radlat = lat / 180.0 * math.pi
    magic = 1 - _EE * math.sin(radlat) ** 2
    sqrtmagic = math.sqrt(magic)
    dlat = (dlat * 180.0) / ((_A * (1 - _EE)) / (magic * sqrtmagic) * math.pi)
    dlon = (dlon * 180.0) / (_A / sqrtmagic * math.cos(radlat) * math.pi)
    return lon + dlon, lat + dlat


def gcj02_to_wgs84(lon: float, lat: float) -> tuple[float, float]:
    if _out_of_china(lon, lat):
        return lon, lat
    mg_lon, mg_lat = wgs84_to_gcj02(lon, lat)
    return lon * 2 - mg_lon, lat * 2 - mg_lat


def gcj02_to_bd09(lon: float, lat: float) -> tuple[float, float]:
    z = math.sqrt(lon * lon + lat * lat) + 0.00002 * math.sin(lat * _X_PI)
    theta = math.atan2(lat, lon) + 0.000003 * math.cos(lon * _X_PI)
    return z * math.cos(theta) + 0.0065, z * math.sin(theta) + 0.006


def bd09_to_gcj02(lon: float, lat: float) -> tuple[float, float]:
    x, y = lon - 0.0065, lat - 0.006
    z = math.sqrt(x * x + y * y) - 0.00002 * math.sin(y * _X_PI)
    theta = math.atan2(y, x) - 0.000003 * math.cos(x * _X_PI)
    return z * math.cos(theta), z * math.sin(theta)


def convert(lon: float, lat: float, source: str, target: str) -> tuple[float, float]:
    """Convert one coordinate pair; the path always goes through GCJ-02."""
    if source == target:
        return lon, lat
    if source == "bd09":
        lon, lat = bd09_to_gcj02(lon, lat)
    elif source == "wgs84":
        lon, lat = wgs84_to_gcj02(lon, lat)
    if target == "wgs84":
        return gcj02_to_wgs84(lon, lat)
    if target == "bd09":
        return gcj02_to_bd09(lon, lat)
    return lon, lat


class CoordinateSystemConversionSettings(nd.NodeSettings):
    main: nd.Section = nd.Section(
        title="坐标系转换",
        description=(
            "在 WGS84 / GCJ-02 / BD-09 之间转换点位坐标。经纬度可以是数值列，也可以是文本型数字。"
        ),
        lon_column=nd.ColumnSelector(
            label="经度列", data_types=[nd.Types.Numeric, nd.Types.String], required=True
        ),
        lat_column=nd.ColumnSelector(
            label="纬度列", data_types=[nd.Types.Numeric, nd.Types.String], required=True
        ),
        source=nd.SingleSelect(
            label="源坐标系",
            options=[("wgs84", "WGS84"), ("gcj02", "GCJ-02 火星坐标"), ("bd09", "BD-09 百度坐标")],
            default="wgs84",
        ),
        target=nd.SingleSelect(
            label="目标坐标系",
            options=[("gcj02", "GCJ-02 火星坐标"), ("wgs84", "WGS84"), ("bd09", "BD-09 百度坐标")],
            default="gcj02",
        ),
        sync_geometry=nd.ToggleSwitch(
            label="同时更新几何列",
            default=True,
            description=(
                "把转换后的坐标写回几何列，下游地图就直接显示新坐标系；关掉则只改经纬度两列。"
            ),
        ),
    )


class CoordinateSystemConversion(nd.CustomNodeBase):
    node_name: str = "Coordinate System Conversion"
    node_category: str = "Spatial"
    node_icon: str = "coordinate_system_conversion__icon.png"
    title: str = "坐标系转换"
    intro: str = "在 WGS84、GCJ-02 与 BD-09 之间转换经纬度"

    settings_schema: CoordinateSystemConversionSettings = CoordinateSystemConversionSettings()

    example_inputs: list[dict[str, list]] = [{"lon": [116.397], "lat": [39.909]}]
    example_settings: dict[str, dict] = {
        "main": {
            "lon_column": "lon",
            "lat_column": "lat",
            "source": "wgs84",
            "target": "gcj02",
            "sync_geometry": True,
        }
    }

    def _geometry_column(self, schema) -> str | None:
        """A shape column kept in step with the coordinates, when the frame has one."""
        for name in ("geometry", "geom", "the_geom", "shape", "wkt"):
            if name in schema and schema[name] == pl.Utf8:
                return name
        return None

    def _move_shapes(self, series: pl.Series, source: str, target: str) -> pl.Series:
        """Rewrite each shape's coordinates, so a downstream map shows the new system."""
        import numpy as np
        import shapely

        geoms = shapely.from_wkt(series.to_list())

        def move(coords):
            out = np.empty_like(coords)
            for index in range(len(coords)):
                x, y = float(coords[index][0]), float(coords[index][1])
                out[index, 0], out[index, 1] = convert(x, y, source, target)
            return out

        return pl.Series(
            shapely.to_wkt(shapely.transform(geoms, move), rounding_precision=9), dtype=pl.Utf8
        )

    def process(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        s = self.settings_schema.main
        lon, lat = s.lon_column.value, s.lat_column.value
        if not lon or not lat:
            return inputs[0]
        source, target = s.source.value or "wgs84", s.target.value or "gcj02"
        # Text columns holding numbers (a CSV read as text, say) are the same values to us.
        frame = inputs[0].with_columns(
            pl.col(lon).cast(pl.Float64, strict=False).alias(lon),
            pl.col(lat).cast(pl.Float64, strict=False).alias(lat),
        )
        struct = pl.struct([pl.col(lon), pl.col(lat)])
        converted = struct.map_elements(
            lambda pair: (
                None
                if pair[lon] is None or pair[lat] is None
                else list(convert(pair[lon], pair[lat], source, target))
            ),
            return_dtype=pl.List(pl.Float64),
        )
        frame = frame.with_columns(
            converted.list.get(0).alias(lon),
            converted.list.get(1).alias(lat),
        )

        if s.sync_geometry.value:
            geometry_column = self._geometry_column(frame.collect_schema())
            if geometry_column:
                frame = frame.with_columns(
                    pl.col(geometry_column)
                    .map_batches(
                        lambda series: self._move_shapes(series, source, target),
                        return_dtype=pl.Utf8,
                    )
                    .alias(geometry_column)
                )
        return frame

    def predict_output_schema(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        # Row-wise conversion needs values, so the schema is the input's with the
        # coordinate columns widened — never computed from a sampled row.
        s = self.settings_schema.main
        lon, lat = s.lon_column.value, s.lat_column.value
        if not lon or not lat:
            return inputs[0]
        return inputs[0].with_columns(pl.col(lon).cast(pl.Float64), pl.col(lat).cast(pl.Float64))
