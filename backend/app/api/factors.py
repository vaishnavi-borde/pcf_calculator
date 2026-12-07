import os
import json
import glob
from fastapi import APIRouter, Query
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from app.services.ingestion.models import NormalizedEmissionFactor, FactorMatchResult
from app.services.lifecycle.models import ActivityDataRequirement
from app.services.ingestion.matching import FactorMatchingEngine

router = APIRouter()

_staged_engine: Optional[FactorMatchingEngine] = None

def get_staged_engine() -> FactorMatchingEngine:
    global _staged_engine
    if _staged_engine is None:
        staging_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../staging"))
        factors = []
        dataset_files = glob.glob(os.path.join(staging_dir, "*.xlsx.json")) + glob.glob(os.path.join(staging_dir, "*.csv.json"))
        for f in dataset_files:
            if f.endswith(".sample.json"):
                continue
            with open(f, "r", encoding="utf-8") as fp:
                data = json.load(fp)
                factors.extend([NormalizedEmissionFactor(**r) for r in data if isinstance(r, dict)])
        _staged_engine = FactorMatchingEngine(factors)
    return _staged_engine

class FactorMatchRequest(BaseModel):
    label: str
    unit: str
    geography: Optional[str] = None
    subregion: Optional[str] = None
    lifecycle_boundary: Optional[str] = None
    accounting_basis: Optional[str] = None
    product_form: Optional[str] = None
    material_origin: Optional[str] = None
    vintage_year: Optional[int] = None

@router.post("/match", response_model=FactorMatchResult)
def match_factor_post(req: FactorMatchRequest):
    engine = get_staged_engine()
    requirement = ActivityDataRequirement(
        id="browser_validation_req",
        label=req.label,
        unit=req.unit,
        geography=req.geography,
        subregion=req.subregion,
        lifecycle_boundary=req.lifecycle_boundary,
        accounting_basis=req.accounting_basis,
        product_form=req.product_form,
        material_origin=req.material_origin
    )
    return engine.match_requirement(
        requirement,
        target_geography=req.geography,
        target_boundary=req.lifecycle_boundary,
        target_vintage=req.vintage_year,
        target_subregion=req.subregion,
        target_accounting_basis=req.accounting_basis
    )

@router.get("/match", response_model=FactorMatchResult)
def match_factor_get(
    label: str = Query(..., description="Activity label or product requirement"),
    unit: str = Query(..., description="Activity physical unit, e.g. kg, kWh, L, tkm"),
    geography: Optional[str] = Query(None, description="Country or region code, e.g. GB, IN, FR, US"),
    subregion: Optional[str] = Query(None, description="Grid or subregion code, e.g. CAMX"),
    lifecycle_boundary: Optional[str] = Query(None, description="Scope or boundary, e.g. Scope 1, Scope 3 WTT, Cradle-to-Gate"),
    accounting_basis: Optional[str] = Query(None, description="Accounting variant, e.g. excl. imports, incl. RES, 100% mineral"),
    product_form: Optional[str] = Query(None, description="Geometric product form, e.g. structural, can_packaging, sheet_coil"),
    material_origin: Optional[str] = Query(None, description="Material source origin, e.g. primary, recycled"),
    vintage_year: Optional[int] = Query(None, description="Target vintage calendar year, e.g. 2026")
):
    return match_factor_post(FactorMatchRequest(
        label=label,
        unit=unit,
        geography=geography,
        subregion=subregion,
        lifecycle_boundary=lifecycle_boundary,
        accounting_basis=accounting_basis,
        product_form=product_form,
        material_origin=material_origin,
        vintage_year=vintage_year
    ))
