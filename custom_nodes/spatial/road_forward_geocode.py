"""道路正解析 —— 五要素 → 经纬度。

这是「点位纠偏+道路逆解析」（经纬度 → 五要素）的反向算子，两者合起来才是完整互转。

输入两种模式：
  · 结构化列：道路码（或路名）+ 方向 + 公里 + 米 + 前后
  · ddms 文本：一列五要素串，如「京沪高速下行1124公里约570米」，自动拆解

输出三个新列，不覆盖输入：fwd_lon / fwd_lat / fwd_status。
fwd_status 为 ambiguous 时坐标留空 —— 宁可空着，也不给一个错几十公里的点
（源数据里 dldm 21700 / 25800 把两条不同的高速挂在同一个道路码下，光凭公里
无法判断是哪条；这时给 run_no 列即可消除歧义）。

执行方式
  一次往返把整批送到 PostGIS 的 sz_rm.fn_road_forward_geocode(jsonb)，
  回传后按行号左连接。不逐行调用，也不走 HTTP。
"""

import polars as pl

from flowfile import node_designer as nd

_KEY = "__ff_fwd_key__"
_ROW = "__ff_fwd_row__"

_OUTPUTS: tuple[tuple[str, type], ...] = (
    ("fwd_lon", pl.Float64),
    ("fwd_lat", pl.Float64),
    ("fwd_status", pl.Utf8),
    ("fwd_cand_cnt", pl.Int32),
)

# SQL 返回的键 → 节点输出列名（前者是函数契约，后者避免和已有 lon/lat 撞名）
_SOURCE = {
    "fwd_lon": "lon",
    "fwd_lat": "lat",
    "fwd_status": "status",
    "fwd_cand_cnt": "cand_cnt",
}

_DIRECTION = {
    "上行": "7", "上": "7", "7": "7", "up": "7",
    "下行": "8", "下": "8", "8": "8", "down": "8",
    "双向": "0", "不分": "0", "0": "0", "": "0",
}


def _norm_direction(value) -> str:
    """把「上行/下行/7/8」统一成 ref_pos 用的方向码。"""
    if value is None:
        return "0"
    return _DIRECTION.get(str(value).strip().lower(), "0")


class RoadForwardGeocodeSettings(nd.NodeSettings):
    mode: nd.Section = nd.Section(
        title="输入方式",
        description=(
            "有「前/后」列就用结构化列（精确，中位 ~12 m）；"
            "只有五要素文本时才用 ddms 解析——高速的 ddms 不输出前/后，"
            "反推会有 ±2×米数 的固有误差（最大近 2 km）。"
        ),
        source=nd.SingleSelect(
            label="解析方式",
            options=[("columns", "结构化列（道路码 + 公里 + 米，推荐）"), ("ddms", "ddms 文本（自动拆解）")],
            default="columns",
        ),
        ddms_column=nd.ColumnSelector(
            label="ddms 列",
            description="仅「ddms 文本」模式使用。例：京沪高速下行1124公里约570米",
        ),
    )

    columns: nd.Section = nd.Section(
        title="五要素列（结构化列模式）",
        description="道路码优先；没有道路码才用路名反查（同名多条路会判为不唯一）。",
        dldm_column=nd.ColumnSelector(label="道路码列"),
        road_name_column=nd.ColumnSelector(label="路名列", description="没有道路码时的备选"),
        km_column=nd.ColumnSelector(label="公里列", data_types=nd.Types.Numeric, required=True),
        m_column=nd.ColumnSelector(label="米列", data_types=nd.Types.Numeric),
        fx_column=nd.ColumnSelector(label="前/后列"),
        direction_column=nd.ColumnSelector(label="方向列", description="上行 / 下行 / 7 / 8，空按不分"),
        run_no_column=nd.ColumnSelector(
            label="链号列（可选）",
            description="同一道路码下有多条物理链时用它指定，消除歧义。",
        ),
    )

    spatial: nd.Section = nd.Section(
        title="空间基础库（PostGIS）",
        description="路网与参照点所在的库。密码选 Flowfile 里已保存的密钥。",
        host=nd.TextInput(label="主机", default="gismap-db-1"),
        port=nd.NumericInput(label="端口", default=5432),
        database=nd.TextInput(label="库名", default="sz_roadmanager_test3"),
        user=nd.TextInput(label="用户", default="ragisdb"),
        password=nd.SecretSelector(label="密码（密钥）", required=True),
        ambiguous_m=nd.NumericInput(
            label="歧义阈值（米）",
            default=2000,
            min_value=1,
            description="同一五要素落到两条候选链上且相距超过此值时判为歧义，不给坐标。",
        ),
    )


class RoadForwardGeocode(nd.CustomNodeBase):
    node_name: str = "Road Forward Geocode"
    node_icon: str = "five_elements_to_coordinates__icon.png"
    node_category: str = "Spatial"
    title: str = "五要素→经纬度"
    intro: str = (
        "把道路 + 方向 + 公里 + 米 换算成经纬度，是「数据附着」的反向。"
        "带「前/后」列时用结构化列模式，中位误差约 12 m；"
        "只有 ddms 文本时误差会到 ±2×米数（高速的 ddms 不含前/后）。"
    )

    settings_schema: RoadForwardGeocodeSettings = RoadForwardGeocodeSettings()

    example_inputs: list[dict[str, list]] = [
        {"ddms": ["京沪高速下行1124公里约570米", "京沪高速上行1123公里约0米"]}
    ]
    example_settings: dict[str, dict] = {
        "mode": {"source": "ddms", "ddms_column": "ddms"},
        "spatial": {
            "host": "gismap-db-1",
            "port": 5432,
            "database": "sz_roadmanager_test3",
            "user": "ragisdb",
            "ambiguous_m": 2000,
        },
    }

    # ── 连接与批量往返 ────────────────────────────────────────────────────
    def _dsn(self, sp) -> dict:
        """密码由框架在执行前解密（SecretSelector）。"""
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

    def _geocode(self, rows: list[dict], sp) -> list[dict]:
        import json

        import psycopg2

        conn = psycopg2.connect(**self._dsn(sp))
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "select sz_rm.fn_road_forward_geocode(%s::jsonb, %s)",
                    (json.dumps(rows, ensure_ascii=False), float(sp.ambiguous_m.value or 2000)),
                )
                return cur.fetchone()[0]
        finally:
            conn.close()

    # ── ddms 文本拆解 ─────────────────────────────────────────────────────
    @staticmethod
    def _parse_ddms(text: str) -> dict:
        """把「京沪高速下行1124公里约570米」拆成 路名/方向/公里/米/前后。

        语法见 sz_rm.fn_compose_ddms：路名 + 侧向 + 参照点 + [公里] + [前|后] + 约 + 米 + 米
        公路没有「公里」和前后，例如「346国道139约312米」。
        """
        import re

        if not text:
            return {}
        pattern = re.compile(
            r"^\s*(?P<lm>.*?)"
            r"(?P<dir>上行|下行)?"
            r"(?P<km>\d+(?:\.\d+)?)"
            r"(?:公里)?"
            r"(?P<fx>前|后)?"
            r"约(?P<ms>\d+(?:\.\d+)?)米\s*$"
        )
        match = pattern.match(str(text))
        if match is None:
            return {}
        return {
            "lm": match.group("lm").strip() or None,
            "cxv": _norm_direction(match.group("dir")),
            "km": match.group("km"),
            "fx": match.group("fx") or "后",
            "ms": match.group("ms"),
        }

    # ── 主流程 ───────────────────────────────────────────────────────────
    def process(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        s, cols, sp = self.settings_schema.mode, self.settings_schema.columns, self.settings_schema.spatial
        use_ddms = (s.source.value or "columns") == "ddms"

        km_col = cols.km_column.value
        ddms_col = s.ddms_column.value
        if use_ddms and not ddms_col:
            raise ValueError("「ddms 文本」模式需要选择 ddms 列。")
        if not use_ddms and not km_col:
            raise ValueError("「结构化列」模式需要选择公里列。")

        keyed = inputs[0].with_row_index(_ROW).with_columns(
            pl.col(_ROW).cast(pl.Utf8).alias(_KEY)
        )

        # 只物化拼 payload 需要的列，且只有这一处
        wanted = {_KEY}
        reasons: dict[str, str] = {}
        if use_ddms:
            wanted.add(ddms_col)
            picked = keyed.select(list(wanted)).collect()
            rows, keys = [], picked[_KEY].to_list()
            for key, text in zip(keys, picked[ddms_col].to_list()):
                parsed = self._parse_ddms(text)
                if parsed:
                    rows.append({"id": key, **parsed})
                else:
                    reasons[key] = "无法解析 ddms"
                    rows.append({})
        else:
            for name in (
                cols.dldm_column.value,
                cols.road_name_column.value,
                km_col,
                cols.m_column.value,
                cols.fx_column.value,
                cols.direction_column.value,
                cols.run_no_column.value,
            ):
                if name:
                    wanted.add(name)
            picked = keyed.select(list(wanted)).collect()
            keys = picked[_KEY].to_list()
            # 一次性取列，避免逐行 to_list() 的 O(n²)
            series = {name: picked[name].to_list() for name in wanted if name != _KEY}

            def values(name):
                return series.get(name) if name else [None] * len(keys)

            dldms = values(cols.dldm_column.value)
            lms = values(cols.road_name_column.value)
            kms = values(km_col)
            mss = values(cols.m_column.value)
            fxs = values(cols.fx_column.value)
            dirs = values(cols.direction_column.value)
            runs = values(cols.run_no_column.value)

            rows = []
            for index, key in enumerate(keys):
                km = kms[index]
                if km is None:
                    reasons[key] = "缺公里数"
                    rows.append({})
                    continue
                dldm = dldms[index]
                run_no = runs[index]
                ms_value = mss[index]
                rows.append(
                    {
                        "id": key,
                        "dldm": None if dldm is None else str(dldm).strip() or None,
                        "lm": lms[index] or None,
                        "cxv": _norm_direction(dirs[index]),
                        # numeric 列在 Polars 里是 Decimal，json.dumps 不认，统一转 float
                        "km": float(km),
                        "ms": 0.0 if ms_value is None else float(ms_value),
                        "fx": (fxs[index] or "后"),
                        "run_no": None if run_no is None else int(run_no),
                    }
                )

        payload = [row for row in rows if row]
        results = self._geocode(payload, sp) if payload else []

        by_key = {str(r.get("id")): r for r in results}
        columns = {_KEY: keys}
        for name, dtype in _OUTPUTS:
            source = _SOURCE[name]
            if name == "fwd_status":
                columns[name] = pl.Series(
                    [
                        by_key[k].get(source)
                        if k in by_key
                        else reasons.get(k, "未匹配到里程碑")
                        for k in keys
                    ],
                    dtype=dtype,
                )
            else:
                columns[name] = pl.Series(
                    [by_key.get(k, {}).get(source) for k in keys], dtype=dtype
                )

        placed = pl.DataFrame(columns).lazy()
        return keyed.join(placed, on=_KEY, how="left").drop(_ROW, _KEY)

    def predict_output_schema(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        """不连库、不算数，只补出 4 个新列的空壳，保证下游能建图。"""
        return inputs[0].with_columns(
            [pl.lit(None, dtype=dtype).alias(name) for name, dtype in _OUTPUTS]
        )
