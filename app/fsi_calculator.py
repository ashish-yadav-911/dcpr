"""
Programmatic FSI Calculator — deterministic, no LLM.
Based on DCPR 2034 Table 12 (Reg 30A) and Reg 31(3) Fungible FSI.

All FSI values come from hard-coded Table 12 rows.
Fungible FSI = (Base + Govt + TDR) × 35%  — ALWAYS 35%, no exceptions.
Total Permissible = Base + Govt + TDR + Fungible
"""

# ── Table 12 rows: (road_min, road_max, base, govt_addl, tdr_ceiling) ────
# road_min is inclusive, road_max is exclusive

TABLE_12_ISLAND_CITY = [
    (0,    9,    1.33, 0.0,  0.0),
    (9,    12,   1.33, 0.50, 0.17),
    (12,   18,   1.33, 0.62, 0.45),
    (18,   27,   1.33, 0.73, 0.64),
    (27,   9999, 1.33, 0.84, 0.83),
]

TABLE_12_SUBURBS = [
    (0,    9,    1.0, 0.0,  0.0),
    (9,    12,   1.0, 0.50, 0.50),
    (12,   18,   1.0, 0.50, 0.70),
    (18,   27,   1.0, 0.50, 0.90),
    (27,   9999, 1.0, 0.50, 1.00),
]

TABLE_12_INDUSTRIAL = [
    (0, 9999, 1.0, 0.0, 0.0),
]

FUNGIBLE_RATE = 0.35  # Always 35% — there is no 50% provision in DCPR 2034


def _normalize_location(location: str) -> str:
    """Normalize location string to 'Island City', 'Suburbs', or 'Industrial'."""
    loc = location.strip().lower()
    if "island" in loc:
        return "Island City"
    return "Suburbs"


def _get_table(location: str, property_type: str) -> list:
    """Select the correct Table 12 based on location and property type."""
    if "industrial" in property_type.lower():
        return TABLE_12_INDUSTRIAL
    if "island" in location.lower():
        return TABLE_12_ISLAND_CITY
    return TABLE_12_SUBURBS


def _lookup_row(table: list, road_width: float) -> tuple[float, float, float]:
    """Find the Table 12 row for the given road width."""
    for low, high, base, govt, tdr in table:
        if low <= road_width < high:
            return base, govt, tdr
    # Fallback: last row (widest road bracket)
    last = table[-1]
    return last[2], last[3], last[4]


def calculate_fsi(location: str, road_width: float, property_type: str = "Residential") -> dict:
    """
    Calculate full FSI breakdown programmatically.

    Returns dict with baseFSI, fungibleFSI, govFSI, tdrCeiling, totalPermissible.
    Each component is a dict with 'value', 'regulation', 'formula'.

    Fungible = (Base + Govt + TDR) × 35%
    Total    = Base + Govt + TDR + Fungible
    """
    norm_loc = _normalize_location(location)
    table = _get_table(location, property_type)
    base, govt, tdr = _lookup_row(table, road_width)

    # ── Core calculation (pure arithmetic, no LLM) ──
    fungible = round((base + govt + tdr) * FUNGIBLE_RATE, 2)
    total = round(base + govt + tdr + fungible, 2)

    return {
        "baseFSI": {
            "value": base,
            "regulation": "Reg 30(A) Table 12",
            "formula": f"DCPR 2034 Table 12 for {norm_loc}, road {road_width}m",
        },
        "fungibleFSI": {
            "value": fungible,
            "regulation": "Reg 31(3)",
            "pct": "35%",
            "formula": f"({base} + {govt} + {tdr}) × 35% = {fungible}",
        },
        "govFSI": {
            "value": govt if govt > 0 else None,
            "regulation": "Reg 30(A) Table 12 Col 5",
            "formula": "Additional FSI on payment of premium at 50% of ASR land rate",
        },
        "tdrCeiling": {
            "value": tdr if tdr > 0 else None,
            "regulation": "Reg 32",
            "formula": "Max TDR loadable per Table 12 Col 6",
        },
        "totalPermissible": total,
    }
