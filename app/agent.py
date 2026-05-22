"""
DCPR 2034 Regulation Agent — Core reasoning engine.
Uses OpenAI to analyse property data against the 3-layer DCPR framework.
FSI numbers are calculated PROGRAMMATICALLY (not by the LLM).
"""

import json
import logging
import time

from openai import OpenAI

from .core import settings
from .fsi_calculator import calculate_fsi, find_eligible_reg33
from .prompt import DCPR_SYSTEM_PROMPT
from .schemas import PropertyInput, RegulationAnalysis

logger = logging.getLogger("dcpr_agent")


def _get_client() -> OpenAI:
    if not settings.OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY not configured")
    return OpenAI(api_key=settings.OPENAI_API_KEY, base_url=settings.OPENAI_BASE_URL)


def _override_fsi(result: dict, data: PropertyInput) -> dict:
    """Replace LLM-generated FSI numbers with deterministic calculator values.

    The LLM determines WHICH regulations apply; this function computes the NUMBERS.
    Formula: Fungible = (Base + Govt + TDR) × 35%
             Total    = Base + Govt + TDR + Fungible
    """
    fsi = calculate_fsi(data.location, data.road_width, data.property_type)

    # Override fsiBreakdown
    result["fsiBreakdown"] = fsi

    # Also patch layer2Base[0] if it exists (the Table 12 entry)
    if result.get("layer2Base") and len(result["layer2Base"]) > 0:
        base_entry = result["layer2Base"][0]
        base_entry["baseFSI"] = fsi["baseFSI"]["value"]
        base_entry["additionalFSI"] = fsi["govFSI"]["value"]
        base_entry["tdrCeiling"] = fsi["tdrCeiling"]["value"]
        base_entry["totalPermissible"] = fsi["totalPermissible"]

    return result


def analyze_property(data: PropertyInput) -> RegulationAnalysis:
    """Run the 3-layer DCPR regulation analysis on property data.

    Pass 1: Send property data + full DCPR knowledge → get structured analysis.
    Pass 2: Override FSI numbers with programmatic calculation.
    """
    client = _get_client()
    start = time.time()

    # Build the user message from input data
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
        temperature=0.1,  # Low temp for deterministic regulatory reasoning
        max_tokens=4000,
        response_format={"type": "json_object"},
    )

    raw = response.choices[0].message.content
    elapsed_ms = int((time.time() - start) * 1000)

    logger.info("DCPR analysis completed in %dms (tokens: %d prompt + %d completion)",
                elapsed_ms,
                response.usage.prompt_tokens if response.usage else 0,
                response.usage.completion_tokens if response.usage else 0)

    # Parse the JSON response
    try:
        result = json.loads(raw)
        result["processingTimeMs"] = elapsed_ms

        # ── Override FSI with programmatic calculation ──
        result = _override_fsi(result, data)

        # ── Override eligible Reg 33 with programmatic checker ──
        result["eligibleReg33"] = find_eligible_reg33(data)

        return RegulationAnalysis(**result)
    except (json.JSONDecodeError, Exception) as e:
        logger.error("Failed to parse LLM response: %s\nRaw: %s", e, raw[:500])
        # Return a minimal valid response with the error
        return RegulationAnalysis(
            summary=f"Analysis failed: {e}. Raw response available in logs.",
            layer1=[],
            layer2Base=[],
            layer2Reg33={"triggered": False, "reason": f"Parse error: {e}"},
            layer3=[],
            missingData=[],
            warnings=[f"LLM response parsing failed: {e}"],
            processingTimeMs=elapsed_ms,
        )
