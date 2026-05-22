"""DCPR Agent API routes."""
import logging
from fastapi import APIRouter, HTTPException
from .agent import analyze_property
from .schemas import PropertyInput, RegulationAnalysis

logger = logging.getLogger("dcpr_agent")
router = APIRouter(tags=["DCPR Regulation Agent"])

@router.post("/analyze", response_model=RegulationAnalysis)
async def analyze(data: PropertyInput):
    try:
        result = analyze_property(data)
        return result
    except RuntimeError as e:
        raise HTTPException(500, str(e))
    except Exception as e:
        logger.error("Analysis failed: %s", e, exc_info=True)
        raise HTTPException(502, f"Regulation analysis failed: {e}")

@router.post("/regulations")
async def regulations(data: PropertyInput):
    try:
        result = analyze_property(data)
        applicable = []
        for r in result.layer1:
            if r.applies:
                applicable.append(r.regulation)
        for r in result.layer2Base:
            if r.applies:
                applicable.append(r.regulation)
        if result.layer2Reg33.triggered and result.layer2Reg33.regulation:
            applicable.append(result.layer2Reg33.regulation)
        # Eligible Reg 33 (physical criteria met, intent flag missing)
        eligible_reg33 = []
        for r in result.eligibleReg33:
            applicable.append(r.regulation)
            eligible_reg33.append({
                "regulation": r.regulation,
                "title": r.title,
                "reason": r.reason,
                "missingInput": r.missingInput,
            })
        for r in result.layer3:
            if r.applies:
                applicable.append(r.regulation)
        # Build FSI breakdown for lightweight response
        fsi_data = None
        if result.fsiBreakdown:
            fb = result.fsiBreakdown
            fsi_data = {
                "baseFSI": fb.baseFSI.model_dump() if fb.baseFSI else None,
                "fungibleFSI": fb.fungibleFSI.model_dump() if fb.fungibleFSI else None,
                "govFSI": fb.govFSI.model_dump() if fb.govFSI else None,
                "tdrCeiling": fb.tdrCeiling.model_dump() if fb.tdrCeiling else None,
                "totalPermissible": fb.totalPermissible,
            }
        return {
            "regulations": applicable,
            "reg33": result.layer2Reg33.regulation if result.layer2Reg33.triggered else None,
            "fsi": result.layer2Reg33.fsi if result.layer2Reg33.triggered else (
                result.fsiBreakdown.totalPermissible if result.fsiBreakdown else (
                    result.layer2Base[0].totalPermissible if result.layer2Base else None
                )
            ),
            "fsiBreakdown": fsi_data,
            "eligibleReg33": eligible_reg33,
            "summary": result.summary,
        }
    except RuntimeError as e:
        raise HTTPException(500, str(e))
    except Exception as e:
        logger.error("Analysis failed: %s", e, exc_info=True)
        raise HTTPException(502, f"Regulation analysis failed: {e}")

@router.get("/fields")
async def get_fields():
    schema = PropertyInput.model_json_schema()
    fields = []
    required = set(schema.get("required", []))
    for name, prop in schema.get("properties", {}).items():
        fields.append({
            "field": name,
            "alias": prop.get("alias") or prop.get("title", name),
            "type": prop.get("type", "string"),
            "required": name in required,
            "description": prop.get("description", ""),
        })
    return {"fields": fields}
