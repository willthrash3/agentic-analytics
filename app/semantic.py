from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from app.settings import get_settings


@dataclass(frozen=True)
class DimensionDefinition:
    name: str
    kind: str
    column: str
    granularity: str | None = None


@dataclass(frozen=True)
class MetricReference:
    name: str
    alias: str


@dataclass(frozen=True)
class MetricDefinition:
    name: str
    label: str
    description: str
    metric_type: str
    model_name: str
    time_dimension: str
    agg: str | None = None
    expr: str | None = None
    numerator: MetricReference | None = None
    denominator: MetricReference | None = None
    input_metrics: tuple[MetricReference, ...] = ()


@dataclass(frozen=True)
class SemanticCatalog:
    fact_table: str
    time_dimension: str
    dimensions: dict[str, DimensionDefinition]
    metrics: dict[str, MetricDefinition]


def _normalize_reference(value: str | dict[str, str]) -> MetricReference:
    if isinstance(value, str):
        return MetricReference(name=value, alias=value)
    return MetricReference(name=value["name"], alias=value.get("alias", value["name"]))


@lru_cache(maxsize=1)
def load_catalog(path: str | Path | None = None) -> SemanticCatalog:
    semantic_path = Path(path or get_settings().semantic_model_path)
    payload = yaml.safe_load(semantic_path.read_text(encoding="utf-8"))
    model = next(item for item in payload["models"] if item.get("semantic_model", {}).get("enabled"))
    semantic_config = model["semantic_model"]

    dimensions: dict[str, DimensionDefinition] = {}
    for column in model.get("columns", []):
        dimension = column.get("dimension")
        if not dimension:
            continue
        name = column.get("name")
        dimensions[name] = DimensionDefinition(
            name=name,
            kind=dimension["type"],
            column=name,
            granularity=column.get("granularity"),
        )

    metrics: dict[str, MetricDefinition] = {}
    for metric in model.get("metrics", []):
        type_params = metric.get("type_params", {})
        metric_type = metric["type"]
        metrics[metric["name"]] = MetricDefinition(
            name=metric["name"],
            label=metric["label"],
            description=metric.get("description", ""),
            metric_type=metric_type,
            model_name=model["name"],
            time_dimension=semantic_config["agg_time_dimension"],
            agg=metric.get("agg") or type_params.get("agg"),
            expr=metric.get("expr") or type_params.get("expr"),
            numerator=_normalize_reference(metric.get("numerator") or type_params["numerator"])
            if metric_type == "ratio"
            else None,
            denominator=_normalize_reference(metric.get("denominator") or type_params["denominator"])
            if metric_type == "ratio"
            else None,
            input_metrics=tuple(
                _normalize_reference(item)
                for item in (metric.get("input_metrics") or type_params.get("input_metrics") or type_params.get("metrics") or [])
            ),
        )

    return SemanticCatalog(
        fact_table=model["name"],
        time_dimension=semantic_config["agg_time_dimension"],
        dimensions=dimensions,
        metrics=metrics,
    )

