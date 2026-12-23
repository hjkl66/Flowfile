"""Bucket a timestamp column into fixed windows.

Point-density analysis almost always needs this one step: a per-event table
becomes a per-window table once every timestamp is folded onto the start of the
window it falls in. Five-minute traffic counts are then just a group by.

The window is aligned to the epoch grid (a 5-minute bucket starts at :00, :05,
:10 ...), so two tables bucketed separately line up without coordination.
`offset_minutes` shifts that grid for agencies whose reporting day starts at
another minute.

Nothing here knows about roads, vehicles or a database — it only truncates time.
"""

import polars as pl

from flowfile import node_designer as nd

# Presets in Polars' duration syntax: fixed traffic/telemetry windows.
_INTERVALS = {
    "1m": "1 分钟",
    "5m": "5 分钟",
    "10m": "10 分钟",
    "15m": "15 分钟",
    "30m": "30 分钟",
    "1h": "1 小时",
    "3h": "3 小时",
    "6h": "6 小时",
    "12h": "12 小时",
    "1d": "1 天",
}


class TimeBucketSettings(nd.NodeSettings):
    time: nd.Section = nd.Section(
        title="① 时间列",
        description=(
            "要做成窗口的那一列。可以是时间类型，也可以是文本"
            "（按下面的格式解析，留空则自动识别）。"
        ),
        column=nd.ColumnSelector(
            label="时间列", required=True, data_types=[nd.Types.AnyDate, nd.Types.String]
        ),
        format=nd.TextInput(
            label="文本格式（可选）",
            description="仅文本列需要，例：%Y-%m-%d %H:%M:%S。留空自动识别。",
        ),
    )

    window: nd.Section = nd.Section(
        title="② 窗口",
        description=(
            "每个事件落在哪个窗口，就记成那个窗口的开始时间。\n"
            "窗口对齐到整点网格：5 分钟窗口就是 :00 :05 :10 ……，分开算的两张表也能对齐。"
        ),
        interval=nd.SingleSelect(
            label="窗口长度",
            options=[(key, label) for key, label in _INTERVALS.items()],
            default="5m",
        ),
        offset_minutes=nd.NumericInput(
            label="网格偏移（分钟）",
            default=0.0,
            description="统计日不从整点开始时用。0 表示 :00 起算。",
        ),
    )

    output: nd.Section = nd.Section(
        title="③ 输出",
        description="原时间列保留，另外加上窗口开始时间（和可选的结束时间）。",
        column_name=nd.TextInput(label="窗口开始列名", default="bucket_start"),
        add_end=nd.ToggleSwitch(
            label="同时输出结束时间",
            description="结束 = 开始 + 窗口长度，方便做区间标注。",
        ),
        end_column_name=nd.TextInput(label="窗口结束列名", default="bucket_end"),
    )


class TimeBucket(nd.CustomNodeBase):
    node_name: str = "Time Bucket"
    node_category: str = "Spatial"
    node_icon: str = "time_bucket__icon.png"
    title: str = "时间分箱"
    intro: str = (
        "把时间列折叠到固定长度窗口的起点。5 分钟流量、15 分钟速度这类统计的第一步，"
        "只对时间做截断，不涉及任何业务字段。"
    )
    author: str = "flowfile-local"
    version: str = "0.1.0"
    tags: list[str] = ["time", "window", "bucket", "resample", "aggregate"]

    number_of_inputs: int = 1
    input_labels: list[str] = ["事件表"]
    number_of_outputs: int = 1

    settings_schema: TimeBucketSettings = TimeBucketSettings()

    example_inputs: list[dict[str, list]] = [
        {"event_time": ["2026-12-13 08:01:12", "2026-12-13 08:04:59", "2026-12-13 08:05:03"]}
    ]
    example_settings: dict[str, dict] = {
        "time": {"column": "event_time"},
        "window": {"interval": "5m", "offset_minutes": 0},
        "output": {"column_name": "bucket_start"},
    }

    def process(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        column, every, offset, start_name, add_end, end_name, fmt = self._settings()
        lf = inputs[0]
        schema = dict(lf.collect_schema())
        taken = {start_name} | ({end_name} if add_end else set())
        for name in sorted(taken):
            if name in schema:
                raise ValueError(f"数据里已经有 '{name}' 这一列了，请换一个输出列名。")

        start = self._start_expr(column, schema, fmt, every, offset)
        additions = [start.alias(start_name)]
        if add_end:
            additions.append((start + _duration(every)).alias(end_name))
        return lf.with_columns(additions)

    def predict_output_schema(self, *inputs: pl.LazyFrame) -> pl.LazyFrame | None:
        column, every, _, start_name, add_end, end_name, _ = self._settings()
        dtype = _output_dtype(inputs[0].collect_schema(), column, every)
        additions = [pl.lit(None, dtype=dtype).alias(start_name)]
        if add_end:
            additions.append(pl.lit(None, dtype=dtype).alias(end_name))
        return inputs[0].with_columns(additions)

    def _settings(self) -> tuple[str, str, int, str, bool, str, str]:
        column = (self.settings_schema.time.column.value or "").strip()
        if not column:
            raise ValueError("「时间列」没有选，请选一列时间。")
        fmt = (self.settings_schema.time.format.value or "").strip()

        window = self.settings_schema.window
        choice = window.interval.value or "5m"
        if choice not in _INTERVALS:
            raise ValueError(f"窗口长度 '{choice}' 不认识，请重新选择。")
        offset = int(float(window.offset_minutes.value or 0))
        if offset < 0 or offset >= 60:
            raise ValueError("「网格偏移」请填 0 到 59 之间的分钟数。")

        out = self.settings_schema.output
        start_name = (out.column_name.value or "bucket_start").strip()
        add_end = bool(out.add_end.value)
        end_name = (out.end_column_name.value or "bucket_end").strip() if add_end else ""
        return column, choice, offset, start_name, add_end, end_name, fmt

    def _start_expr(
        self, column: str, schema: dict, fmt: str, every: str, offset: int
    ) -> pl.Expr:
        if column not in schema:
            raise ValueError(f"时间列 '{column}' 不在数据里。现有列：{', '.join(schema)}")
        dtype = schema[column]
        if dtype == pl.Utf8:
            text = pl.col(column)
            base = (
                text.str.to_datetime(fmt, strict=False)
                if fmt
                else text.str.to_datetime(strict=False)
            )
        elif isinstance(dtype, pl.Datetime):
            base = pl.col(column)
        elif dtype == pl.Date:
            # A sub-day window needs a clock; a whole-day one keeps the Date type.
            base = pl.col(column) if every.endswith("d") else pl.col(column).cast(pl.Datetime)
        else:
            raise ValueError(
                f"时间列 '{column}' 是 {dtype}，不是时间。请选一列时间，"
                "或把文本列选进来让本节点解析。"
            )
        if not offset:
            return base.dt.truncate(every)
        shift = pl.duration(minutes=offset)
        return (base - shift).dt.truncate(every) + shift


def _output_dtype(schema: dict, column: str, every: str) -> type[pl.DataType]:
    if schema.get(column) == pl.Date and every.endswith("d"):
        return pl.Date
    return pl.Datetime


def _duration(every: str) -> pl.Expr:
    """A Polars duration from the same '5m' / '6h' / '1d' spec used for truncate."""
    amount, unit = int(every[:-1]), every[-1]
    if unit == "m":
        return pl.duration(minutes=amount)
    if unit == "h":
        return pl.duration(hours=amount)
    return pl.duration(days=amount)
