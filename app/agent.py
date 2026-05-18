"""DCPR 2034 Regulation Agent — Core reasoning engine."""
import json
import logging
import time
from openai import OpenAI
from .core import settings
from .prompt import DCPR_SYSTEM_PROMPT
from .schemas import PropertyInput, RegulationAnalysis

logger = logging.getLogger("dcpr_agent")

def _get_client() -> OpenAI:
    if not settings.OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY not configured")
    return OpenAI(api_key=settings.OPENAI_API_KEY, base_url=settings.OPENAI_BASE_URL)

def analyze_property(data: PropertyInput) -> RegulationAnalysis:
    client = _get_client()
    start = time.time()
    payload = data.model_dump(exclude_none=True, by_alias=True)
    user_msg = f"Analyse this property and determine all applicable DCPR 2034 regulations:\n\n{json.dumps(payload, indent=2)}"
    logger.info("DCPR analysis request: plot=%s sqm, location=%s, road=%sm, type=%s",
                data.plot_sqm, data.location, data.road_width, data.property_type)
    response = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": DCPR_SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ],
        temperature=0.1,
        max_tokens=4000,
        response_format={"type": "json_object"},
    )
    raw = response.choices[0].message.content
    elapsed_ms = int((time.time() - start) * 1000)
    logger.info("DCPR analysis completed in %dms", elapsed_ms)
    try:
        result = json.loads(raw)
        result["processingTimeMs"] = elapsed_ms
        return RegulationAnalysis(**result)
    except (json.JSONDecodeError, Exception) as e:
        logger.error("Failed to parse LLM response: %s\nRaw: %s", e, raw[:500])
        return RegulationAnalysis(
            summary=f"Analysis failed: {e}. Raw response available in logs.",
            layer1=[], layer2Base=[],
            layer2Reg33={"triggered": False, "reason": f"Parse error: {e}"},
            layer3=[], missingData=[], warnings=[f"LLM response parsing failed: {e}"],
            processingTimeMs=elapsed_ms,
        )
