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
        for r in result.layer3:
            if r.applies:
                applicable.append(r.regulation)
        return {
            "regulations": applicable,
            "reg33": result.layer2Reg33.regulation if result.layer2Reg33.triggered else None,
            "fsi": result.layer2Reg33.fsi if result.layer2Reg33.triggered else (
                result.layer2Base[0].totalPermissible if result.layer2Base else None
            ),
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
