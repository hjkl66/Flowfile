"""Spatial Snap —— 点位纠偏 + 道路逆解析（经纬度 → 路网 + 五要素）。

一次空间查询同时给出两件事：
  1. 纠偏：把点拉到最近的道路线上，给出 snap_lon / snap_lat / snap_dist_m
  2. 逆解析：给出这条路 + 侧向 + 最近参照点 + 沿线里程 + 五要素文本（ddms）

原始经纬度绝不覆盖：结果全部是新列，配 snap_status 说明可信度。

执行方式
  节点在 core 内跑（execution_location = local），把「只有 id/lon/lat 的小表」
  一次性送到 PostGIS 的 sz_rm.fn_snap_points(jsonb)，回传后按行号左连接回去。
  一个批次一次往返，不逐行调用，也不走 HTTP。

依赖
  空间基础库（路网 100m 段 + 参照点 + 路网属性）已建在某个 PostGIS 库里。
  连接参数在节点设置里填，密码用 Flowfile 的「密钥」引用（SecretSelector），
  所以自定义节点不需要、也不允许导入 flowfile_core 的内部模块。
"""

import polars as pl

from flowfile import node_designer as nd

_KEY = "__ff_snap_key__"
_ROW = "__ff_snap_row__"

# (输出列名, dtype) —— 全部新增，不覆盖输入
_OUTPUTS: tuple[tuple[str, type], ...] = (
    ("snap_lon", pl.Float64),
    ("snap_lat", pl.Float64),
    ("snap_dist_m", pl.Float64),
    ("snap_status", pl.Utf8),
    ("dldm", pl.Utf8),
    ("road_name", pl.Utf8),
    ("road_class", pl.Utf8),
    ("cx", pl.Utf8),
    ("xzqh", pl.Utf8),
    ("ref_type", pl.Utf8),
    ("ref_point", pl.Utf8),
    ("km_m", pl.Float64),
    ("fx", pl.Utf8),
    ("ddms", pl.Utf8),
)


class SpatialSnapSettings(nd.NodeSettings):
    main: nd.Section = nd.Section(
        title="点位纠偏 + 道路逆解析",
        description=(
            "把经纬度拉到最近的道路上，输出纠偏坐标（snap_lon / snap_lat）与道路五要素（ddms）。"
            "原始经纬度保持不变。"
        ),
        lon_column=nd.ColumnSelector(
            label="经度列", data_types=nd.Types.Numeric, required=True
        ),
        lat_column=nd.ColumnSelector(
            label="纬度列", data_types=nd.Types.Numeric, required=True
        ),
    )

    spatial: nd.Section = nd.Section(
        title="空间基础库（PostGIS）",
        description=(
            "路网与参照点所在的库。密码选 Flowfile 里已保存的密钥；半径单位都是米。"
        ),
        host=nd.TextInput(label="主机", default="gismap-db-1"),
        port=nd.NumericInput(label="端口", default=5432),
        database=nd.TextInput(label="库名", default="sz_roadmanager_test3"),
        user=nd.TextInput(label="用户", default="ragisdb"),
        password=nd.SecretSelector(label="密码（密钥）", required=True),
        radius_m=nd.NumericInput(label="主通道半径（米）", default=50),
        fallback_m=nd.NumericInput(label="兜底半径（米）", default=500),
        max_ref_gap_m=nd.NumericInput(label="参照点最大距离（米）", default=3000),
    )


class SpatialSnap(nd.CustomNodeBase):
    node_name: str = "Spatial Snap"
    node_icon: str = "data_attachment__icon.png"
    node_category: str = "Spatial"
    title: str = "数据附着"
    intro: str = "把经纬度拉到路网上，并把道路五要素（路名、方向、参照点、公里米）附着到每一行"

    settings_schema: SpatialSnapSettings = SpatialSnapSettings()

    example_inputs: list[dict[str, list]] = [
        {"lon": [120.850371, 120.773894], "lat": [31.250297, 31.373018]}
    ]
    example_settings: dict[str, dict] = {
        "main": {"lon_column": "lon", "lat_column": "lat"},
        "spatial": {
            "host": "gismap-db-1",
            "port": 5432,
            "database": "sz_roadmanager_test3",
            "user": "ragisdb",
            "radius_m": 50,
            "fallback_m": 500,
            "max_ref_gap_m": 3000,
        },
    }

    def _dsn(self, sp: SpatialSnapSettings) -> dict:
        """从设置拼 DSN。密码由框架在执行前解密（SecretSelector）。"""
        secret = sp.password.secret_value
        if secret is None:
            raise ValueError("请选择空间基础库的密码密钥（设置 → 密钥）。")
        return {
            "host": (sp.host.value or "localhost").strip(),
            "port": int(sp.port.value or 5432),
            "dbname": (sp.database.value or "").strip(),
            "user": (sp.user.value or "").strip(),
            "password": secret.get_secret_value(),
            "connect_timeout": 10,
        }

    def _snap(self, points: list[dict], sp: SpatialSnapSettings) -> list[dict]:
        """一次往返把所有点送到空间库。"""
        import json

        import psycopg2

        conn = psycopg2.connect(**self._dsn(sp))
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "select sz_rm.fn_snap_points(%s::jsonb, %s, %s, %s)",
                    (
                        json.dumps(points, ensure_ascii=False),
                        float(sp.radius_m.value or 50),
                        float(sp.fallback_m.value or 500),
                        float(sp.max_ref_gap_m.value or 3000),
                    ),
                )
                return cur.fetchone()[0]
        finally:
            conn.close()

    def process(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        s, sp = self.settings_schema.main, self.settings_schema.spatial
        lon_col, lat_col = s.lon_column.value, s.lat_column.value
        if not lon_col or not lat_col:
            raise ValueError("请选择经度列和纬度列。")

        # 只物化 3 列坐标，且只有这一处
        keyed = inputs[0].with_row_index(_ROW).with_columns(
            pl.col(_ROW).cast(pl.Utf8).alias(_KEY)
        )
        picked = keyed.select([_KEY, lon_col, lat_col]).collect()

        payload = [
            {"id": k, "lon": lo, "lat": la}
            for k, lo, la in zip(
                picked[_KEY].to_list(),
                picked[lon_col].to_list(),
                picked[lat_col].to_list(),
            )
            if lo is not None and la is not None
        ]
        results = self._snap(payload, sp) if payload else []

        by_key = {str(r.get("id")): r for r in results}
        keys = picked[_KEY].to_list()
        columns = {_KEY: keys}
        for name, dtype in _OUTPUTS:
            columns[name] = pl.Series(
                [by_key.get(k, {}).get(name) for k in keys], dtype=dtype
            )

        snapped = pl.DataFrame(columns).lazy()
        return keyed.join(snapped, on=_KEY, how="left").drop(_ROW, _KEY)

    def predict_output_schema(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        """不连库、不算数，只补出 14 个新列的空壳，保证下游能建图。"""
        return inputs[0].with_columns(
            [pl.lit(None, dtype=dtype).alias(name) for name, dtype in _OUTPUTS]
        )
