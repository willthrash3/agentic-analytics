from __future__ import annotations

from functools import reduce
from typing import Iterable

import numpy as np
import pandas as pd
from sqlalchemy import text

from app.database import get_engine
from app.semantic import MetricDefinition, SemanticCatalog


def build_fact_query(table_name: str, start_date=None, end_date=None) -> tuple[str, dict]:
    sql = f"select * from {table_name}"
    params = {}
    clauses = []
    if start_date is not None:
        clauses.append("metric_date >= :start_date")
        params["start_date"] = start_date
    if end_date is not None:
        clauses.append("metric_date <= :end_date")
        params["end_date"] = end_date
    if clauses:
        sql = f"{sql} where {' and '.join(clauses)}"
    return sql, params


def load_fact_frame(catalog: SemanticCatalog, start_date=None, end_date=None) -> pd.DataFrame:
    sql, params = build_fact_query(catalog.fact_table, start_date=start_date, end_date=end_date)
    frame = pd.read_sql_query(text(sql), get_engine(), params=params)
    frame["metric_date"] = pd.to_datetime(frame["metric_date"]).dt.date
    return frame


def filter_fact_frame(frame: pd.DataFrame, filters: dict[str, str] | None = None) -> pd.DataFrame:
    if not filters:
        return frame.copy()
    filtered = frame.copy()
    for key, value in filters.items():
        filtered = filtered.loc[filtered[key] == value]
    return filtered


def _grouped_sum(frame: pd.DataFrame, column: str, group_by: list[str]) -> pd.DataFrame:
    if not group_by:
        return pd.DataFrame({"value": [frame[column].sum()]})
    return frame.groupby(group_by, dropna=False, as_index=False)[column].sum().rename(columns={column: "value"})


def _merge_metric_frames(frames: list[pd.DataFrame], group_by: list[str]) -> pd.DataFrame:
    if not frames:
        return pd.DataFrame(columns=[*group_by, "value"])
    if len(frames) == 1:
        return frames[0]
    return reduce(lambda left, right: left.merge(right, on=group_by, how="outer"), frames)


def _compute_metric(metric: MetricDefinition, frame: pd.DataFrame, catalog: SemanticCatalog, group_by: list[str], cache: dict[str, pd.DataFrame]):
    if metric.name in cache:
        return cache[metric.name].copy()

    if metric.metric_type == "simple":
        column = metric.expr or metric.name
        if metric.agg != "sum":
            raise ValueError(f"Unsupported aggregate {metric.agg}")
        result = _grouped_sum(frame, column, group_by)
    elif metric.metric_type == "ratio":
        numerator = _compute_metric(catalog.metrics[metric.numerator.name], frame, catalog, group_by, cache).rename(
            columns={"value": "numerator"}
        )
        denominator = _compute_metric(catalog.metrics[metric.denominator.name], frame, catalog, group_by, cache).rename(
            columns={"value": "denominator"}
        )
        merged = numerator.merge(denominator, on=group_by, how="outer").fillna(0.0)
        merged["value"] = merged["numerator"] / merged["denominator"].replace({0.0: np.nan})
        result = merged[[*group_by, "value"]].fillna(0.0)
    elif metric.metric_type == "derived":
        source_frames = []
        for reference in metric.input_metrics:
            source = _compute_metric(catalog.metrics[reference.name], frame, catalog, group_by, cache).rename(
                columns={"value": reference.alias}
            )
            source_frames.append(source)
        merged = _merge_metric_frames(source_frames, group_by).fillna(0.0)
        merged["value"] = merged.eval(metric.expr, engine="python")
        result = merged[[*group_by, "value"]]
    else:
        raise ValueError(f"Unsupported metric type {metric.metric_type}")

    cache[metric.name] = result.copy()
    return result


def compute_metric_frame(frame: pd.DataFrame, catalog: SemanticCatalog, metric_key: str, group_by: Iterable[str]) -> pd.DataFrame:
    metric = catalog.metrics[metric_key]
    groups = list(group_by)
    if not groups:
        working = frame.copy()
        working["__group_key"] = "all"
        result = _compute_metric(metric, working, catalog, ["__group_key"], cache={}).drop(columns=["__group_key"])
        return result.reset_index(drop=True)
    result = _compute_metric(metric, frame, catalog, groups, cache={})
    return result.sort_values(groups)


def compute_metric_scalar(frame: pd.DataFrame, catalog: SemanticCatalog, metric_key: str) -> float:
    result = compute_metric_frame(frame, catalog, metric_key, [])
    if result.empty:
        return 0.0
    return float(result.iloc[0]["value"])
