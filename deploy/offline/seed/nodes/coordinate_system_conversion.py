"""Coordinate system conversion between WGS84, GCJ-02 and BD-09."""

import math

import polars as pl

from flowfile import node_designer as nd

import numpy as np

_PI = math.pi


def _tl_p(x, y):
    r = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * np.sqrt(np.abs(x))
    r = r + (20.0 * np.sin(6.0 * x * _PI) + 20.0 * np.sin(2.0 * x * _PI)) * 2.0 / 3.0
    r = r + (20.0 * np.sin(y * _PI) + 40.0 * np.sin(y / 3.0 * _PI)) * 2.0 / 3.0
    r = r + (160.0 * np.sin(y / 12.0 * _PI) + 320.0 * np.sin(y * _PI / 30.0)) * 2.0 / 3.0
    return r


def _tn_p(x, y):
    r = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * np.sqrt(np.abs(x))
    r = r + (20.0 * np.sin(6.0 * x * _PI) + 20.0 * np.sin(2.0 * x * _PI)) * 2.0 / 3.0
    r = r + (20.0 * np.sin(x * _PI) + 40.0 * np.sin(x / 3.0 * _PI)) * 2.0 / 3.0
    r = r + (150.0 * np.sin(x / 12.0 * _PI) + 300.0 * np.sin(x / 30.0 * _PI)) * 2.0 / 3.0
    return r


def _wgs2gcj_np(lon, lat):
    dlat = _tl_p(lon - 105.0, lat - 35.0)
    dlon = _tn_p(lon - 105.0, lat - 35.0)
    radlat = lat / 180.0 * _PI
    magic = 1 - _EE * np.sin(radlat) ** 2
    sq = np.sqrt(magic)
    dlat = (dlat * 180.0) / ((_A * (1 - _EE)) / (magic * sq) * _PI)
    dlon = (dlon * 180.0) / (_A / sq * np.cos(radlat) * _PI)
    return lon + dlon, lat + dlat


def _bd2gcj_np(lon, lat):
    x, y = lon - 0.0065, lat - 0.006
    z = np.sqrt(x * x + y * y) - 0.00002 * np.sin(y * _X_PI)
    theta = np.arctan2(y, x) - 0.000003 * np.cos(x * _X_PI)
    return z * np.cos(theta), z * np.sin(theta)


def _gcj2bd_np(lon, lat):
    z = np.sqrt(lon * lon + lat * lat) + 0.00002 * np.sin(lat * _X_PI)
    theta = np.arctan2(lat, lon) + 0.000003 * np.cos(lon * _X_PI)
    return z * np.cos(theta) + 0.0065, z * np.sin(theta) + 0.006


def _shift_arrays(lon, lat, source, target):
    """Numpy twin of `convert`, so a shape's vertices move in one pass."""
    if source == target:
        return lon, lat
    inside = (lon > 73.66) & (lon < 135.05) & (lat > 3.86) & (lat < 53.55)
    if source == "bd09":
        lon, lat = _bd2gcj_np(lon, lat)
    elif source == "wgs84":
        g_lon, g_lat = _wgs2gcj_np(lon, lat)
        lon, lat = np.where(inside, g_lon, lon), np.where(inside, g_lat, lat)
    if target == "wgs84":
        g_lon, g_lat = _wgs2gcj_np(lon, lat)
        lon, lat = np.where(inside, 2 * lon - g_lon, lon), np.where(inside, 2 * lat - g_lat, lat)
    elif target == "bd09":
        lon, lat = _gcj2bd_np(lon, lat)
    return lon, lat


def _pair_exprs(lon: pl.Expr, lat: pl.Expr, source: str, target: str) -> tuple[pl.Expr, pl.Expr]:
    """Polars expression twin of `convert`, applied to two columns."""
    if source == target:
        return lon, lat

    def wgs2gcj(lo, la):
        dlat = _tl_expr(lo - 105.0, la - 35.0)
        dlon = _tn_expr(lo - 105.0, la - 35.0)
        radlat = la / 180.0 * _PI
        magic = 1 - _EE * radlat.sin() ** 2
        sq = magic.sqrt()
        dlat = (dlat * 180.0) / ((_A * (1 - _EE)) / (magic * sq) * _PI)
        dlon = (dlon * 180.0) / (_A / sq * radlat.cos() * _PI)
        return lo + dlon, la + dlat

    inside = (lon > 73.66) & (lon < 135.05) & (lat > 3.86) & (lat < 53.55)
    if source == "bd09":
        x, y = lon - 0.0065, lat - 0.006
        z = (x * x + y * y).sqrt() - 0.00002 * (y * _X_PI).sin()
        theta = pl.arctan2(y, x) - 0.000003 * (x * _X_PI).cos()
        lon, lat = z * theta.cos(), z * theta.sin()
    elif source == "wgs84":
        g_lon, g_lat = wgs2gcj(lon, lat)
        lon, lat = pl.when(inside).then(g_lon).otherwise(lon), pl.when(inside).then(g_lat).otherwise(lat)
    if target == "wgs84":
        g_lon, g_lat = wgs2gcj(lon, lat)
        lon, lat = pl.when(inside).then(2 * lon - g_lon).otherwise(lon), pl.when(inside).then(2 * lat - g_lat).otherwise(lat)
    elif target == "bd09":
        z = (lon * lon + lat * lat).sqrt() + 0.00002 * (lat * _X_PI).sin()
        theta = pl.arctan2(lat, lon) + 0.000003 * (lon * _X_PI).cos()
        lon, lat = z * theta.cos() + 0.0065, z * theta.sin() + 0.006
    return lon, lat


def _tl_expr(x: pl.Expr, y: pl.Expr) -> pl.Expr:
    r = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * x.abs().sqrt()
    r = r + (20.0 * (6.0 * x * _PI).sin() + 20.0 * (2.0 * x * _PI).sin()) * 2.0 / 3.0
    r = r + (20.0 * (y * _PI).sin() + 40.0 * (y / 3.0 * _PI).sin()) * 2.0 / 3.0
    r = r + (160.0 * (y / 12.0 * _PI).sin() + 320.0 * (y * _PI / 30.0).sin()) * 2.0 / 3.0
    return r


def _tn_expr(x: pl.Expr, y: pl.Expr) -> pl.Expr:
    r = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * x.abs().sqrt()
    r = r + (20.0 * (6.0 * x * _PI).sin() + 20.0 * (2.0 * x * _PI).sin()) * 2.0 / 3.0
    r = r + (20.0 * (x * _PI).sin() + 40.0 * (x / 3.0 * _PI).sin()) * 2.0 / 3.0
    r = r + (150.0 * (x / 12.0 * _PI).sin() + 300.0 * (x / 30.0 * _PI).sin()) * 2.0 / 3.0
    return r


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
        geometry_column=nd.ColumnSelector(
            label="几何列（可选）",
            data_types=[nd.Types.String, nd.Types.Binary],
            description="要把坐标一起改写的形状列。留空则自动找 geometry / geom / wkt 这类名字。",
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
        """The shape column to keep in step: the one picked, else a conventional name."""
        picked = (self.settings_schema.main.geometry_column.value or "").strip()
        if picked:
            if picked not in schema:
                raise ValueError(f"「几何列」'{picked}' 不在数据里。现有列：{', '.join(schema)}")
            return picked
        for name in ("geometry", "geom", "the_geom", "shape", "wkt"):
            if name in schema and schema[name] == pl.Utf8:
                return name
        return None

    def _move_shapes(self, series: pl.Series, source: str, target: str) -> pl.Series:
        """Rewrite each shape's coordinates, so a downstream map shows the new system."""
        import shapely

        geoms = shapely.from_wkt(series.to_list())
        coords = shapely.get_coordinates(geoms)
        if not len(coords):
            return series
        lon, lat = _shift_arrays(coords[:, 0], coords[:, 1], source, target)
        moved = shapely.set_coordinates(geoms, np.column_stack([lon, lat]))
        return pl.Series(shapely.to_wkt(moved, rounding_precision=9), dtype=pl.Utf8)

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
        schema = dict(frame.collect_schema())
        for name, label in ((lon, "经度列"), (lat, "纬度列")):
            if name not in schema:
                raise ValueError(f"「{label}」'{name}' 不在数据里。现有列：{', '.join(schema)}")

        new_lon, new_lat = _pair_exprs(pl.col(lon), pl.col(lat), source, target)
        frame = frame.with_columns(new_lon.alias(lon), new_lat.alias(lat))

        if s.sync_geometry.value:
            geometry_column = self._geometry_column(dict(frame.collect_schema()))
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
