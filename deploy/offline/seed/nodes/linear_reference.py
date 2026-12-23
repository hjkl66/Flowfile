"""Turn a snapped position into a station along a road (linear referencing).

"Snap To Layer" reports ``snap_frac``: where a point fell along the matched line,
as a 0..1 position. Multiply that by the segment's length and add the segment's
own start station and you have the station a traffic engineer reads off a
milestone — ``km_m``.

This node is pure table arithmetic: no geometry, no database. Join the snap
result to the segment dimension table first (an ordinary Join), then run this.

    km_m = (start_km + frac * length) * unit_factor      # unit_factor → metres

A row without a fraction (a point that matched an area, or none at all) comes
out null rather than 0, so a wrong station cannot be mistaken for a real one.
"""

import polars as pl

from flowfile import node_designer as nd

METRES_PER_UNIT = {"meters": 1.0, "kilometers": 1000.0, "miles": 1609.344}


class LinearReferenceSettings(nd.NodeSettings):
    main: nd.Section = nd.Section(
        title="里程换算",
        description=(
            "km_m = 段起点里程 + 吸附比例 × 段长（统一换算成米）。\n"
            "先按要素 ID 把「吸附到图层」的结果和段维表 Join 起来，再跑本节点。\n"
            "没有吸附比例的行（匹配到面、或没匹配上）输出空值，而不是 0。"
        ),
        frac_column=nd.ColumnSelector(
            label="吸附比例列（0~1）",
            data_types=nd.Types.Numeric,
            required=True,
        ),
        length_column=nd.ColumnSelector(
            label="段长列",
            data_types=nd.Types.Numeric,
            required=True,
        ),
        start_column=nd.ColumnSelector(
            label="段起点里程列（可选）",
            data_types=nd.Types.Numeric,
        ),
        unit=nd.SingleSelect(
            label="段长 / 起点里程的单位",
            options=[("meters", "米"), ("kilometers", "公里"), ("miles", "英里")],
            default="meters",
        ),
        out_column=nd.TextInput(label="输出列名", default="km_m"),
    )


class LinearReference(nd.CustomNodeBase):
    node_name: str = "Linear Reference"
    node_category: str = "Spatial"
    node_icon: str = "linear_reference__icon.png"
    title: str = "沿线里程"
    intro: str = (
        "把吸附比例换算成沿线里程（米）。纯表计算，不连库、不算几何："
        "段起点里程 + 比例 × 段长。"
    )
    author: str = "flowfile-local"
    version: str = "0.1.0"
    tags: list[str] = ["geospatial", "linear-reference", "station", "km"]

    number_of_inputs: int = 1
    number_of_outputs: int = 1

    settings_schema: LinearReferenceSettings = LinearReferenceSettings()

    example_inputs: list[dict[str, list]] = [
        {
            "seg_id": ["S1", "S2", "S3"],
            "snap_frac": [0.25, 1.0, None],
            "seg_len_m": [100.0, 100.0, 100.0],
            "seg_start_m": [0.0, 100.0, 200.0],
        }
    ]
    example_settings: dict[str, dict] = {
        "main": {
            "frac_column": "snap_frac",
            "length_column": "seg_len_m",
            "start_column": "seg_start_m",
            "unit": "meters",
            "out_column": "km_m",
        }
    }

    def _factor(self) -> float:
        unit = self.settings_schema.main.unit.value or "meters"
        if unit not in METRES_PER_UNIT:
            raise ValueError(f"单位 '{unit}' 不是以下之一：meters, kilometers, miles。")
        return METRES_PER_UNIT[unit]

    def process(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        cfg = self.settings_schema.main
        frac = (cfg.frac_column.value or "").strip()
        length = (cfg.length_column.value or "").strip()
        if not frac or not length:
            raise ValueError("请选择「吸附比例列」和「段长列」。")
        out_name = (cfg.out_column.value or "km_m").strip() or "km_m"
        start = (cfg.start_column.value or "").strip()
        factor = self._factor()

        lf = inputs[0]
        schema = dict(lf.collect_schema())
        for name, label in ((frac, "吸附比例列"), (length, "段长列")):
            if name not in schema:
                raise ValueError(f"{label} '{name}' 不在数据里。现有列：{', '.join(schema)}")
        if start and start not in schema:
            raise ValueError(f"段起点里程列 '{start}' 不在数据里。现有列：{', '.join(schema)}")

        station = pl.col(frac).cast(pl.Float64) * pl.col(length).cast(pl.Float64)
        if start:
            station = pl.col(start).cast(pl.Float64) + station
        return lf.with_columns((station * factor).alias(out_name))

    def predict_output_schema(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        cfg = self.settings_schema.main
        out_name = (cfg.out_column.value or "km_m").strip() or "km_m"
        return inputs[0].with_columns(pl.lit(None, dtype=pl.Float64).alias(out_name))
