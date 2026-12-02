"""
models.py - DPv2-IS Strict Pydantic v2 Request/Response Schemas for nex-astro-gt.
"""
from __future__ import annotations

from enum import Enum
from typing import Annotated, List, Union
from pydantic import BaseModel, ConfigDict, Field

OPENAI_STRICT_CONFIG = ConfigDict(
    extra="forbid",
    populate_by_name=True,
    validate_assignment=True,
    json_schema_extra={"additionalProperties": False},
)


class HouseSystemTag(str, Enum):
    PLACIDUS = "placidus"
    PORPHYRY = "porphyry"
    WHOLE_SIGN = "whole_sign"
    EQUAL = "equal"


class ChartRequest(BaseModel):
    model_config = OPENAI_STRICT_CONFIG
    utc: Annotated[str, Field(..., min_length=10, max_length=64, description="ISO-8601 UTC timestamp.", json_schema_extra={"example": "1990-06-15T14:30:00Z"})]
    lat: Annotated[float, Field(..., ge=-90.0, le=90.0, description="Observer latitude in degrees.", json_schema_extra={"example": 40.7128})]
    lon: Annotated[float, Field(..., ge=-180.0, le=180.0, description="Observer longitude in degrees.", json_schema_extra={"example": -74.006})]
    house_system: Annotated[HouseSystemTag, Field(..., description="House division system.", json_schema_extra={"example": "placidus"})]


class EphemerisRequest(BaseModel):
    model_config = OPENAI_STRICT_CONFIG
    utc: Annotated[str, Field(..., min_length=10, max_length=64, description="ISO-8601 UTC timestamp.", json_schema_extra={"example": "2026-12-02T12:00:00Z"})]
    bodies: Annotated[Union[List[str], None], Field(..., description="Optional body filter list or null.", json_schema_extra={"example": None})]


class SynastryRequest(BaseModel):
    model_config = OPENAI_STRICT_CONFIG
    utc_a: Annotated[str, Field(..., min_length=10, max_length=64, description="Subject A ISO-8601 UTC timestamp.", json_schema_extra={"example": "1990-06-15T14:30:00Z"})]
    utc_b: Annotated[str, Field(..., min_length=10, max_length=64, description="Subject B ISO-8601 UTC timestamp.", json_schema_extra={"example": "1992-11-03T08:15:00Z"})]
    lat_a: Annotated[float, Field(..., ge=-90.0, le=90.0, description="Subject A latitude.", json_schema_extra={"example": 40.7128})]
    lon_a: Annotated[float, Field(..., ge=-180.0, le=180.0, description="Subject A longitude.", json_schema_extra={"example": -74.006})]
    lat_b: Annotated[float, Field(..., ge=-90.0, le=90.0, description="Subject B latitude.", json_schema_extra={"example": 34.0522})]
    lon_b: Annotated[float, Field(..., ge=-180.0, le=180.0, description="Subject B longitude.", json_schema_extra={"example": -118.2437})]
    house_system: Annotated[HouseSystemTag, Field(..., description="House division system.", json_schema_extra={"example": "placidus"})]


ChartRequest.model_rebuild()
EphemerisRequest.model_rebuild()
SynastryRequest.model_rebuild()
