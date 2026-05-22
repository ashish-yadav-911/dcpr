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


def find_eligible_reg33(data) -> list[dict]:
    """
    Programmatically determine which Reg 33 clauses the property is ELIGIBLE for.

    A regulation is 'eligible' when the property meets all PHYSICAL criteria
    (road width, location, zone, plot area, owner type, reservation status)
    but the developer hasn't checked the intent flag yet.

    This is pure Python logic — no LLM involvement.
    Returns list of dicts: [{regulation, title, reason, missingInput}, ...]
    """
    eligible = []

    road = getattr(data, "road_width", 0) or 0
    location = str(getattr(data, "location", "") or "").lower()
    zone = str(getattr(data, "zone", "") or "").lower()
    plot = getattr(data, "plot_sqm", 0) or 0
    owner = str(getattr(data, "owner_type", "") or "").lower()
    dp_res = getattr(data, "dp_reservation", None)
    has_reservation = dp_res is not None and str(dp_res).strip().lower() not in ("", "none", "null")
    prop_type = str(getattr(data, "property_type", "") or "").lower()

    # Helper: is private owner?
    is_private = owner in ("", "private") or "private" in owner

    # ── 33(20B) Affordable Housing — Private Plot ──
    # Physical: road ≥ 12m, private plot, no DP reservation
    # Intent: ahIntent
    if road >= 12 and is_private and not has_reservation:
        if not getattr(data, "ah_intent", None):
            eligible.append({
                "regulation": "Reg 33(20B)",
                "title": "Affordable Housing — Private Plot",
                "reason": f"Road width {road}m ≥ 12m, private plot, no DP reservation. "
                          "Developer can opt in by declaring affordable housing intent (FSI up to 4.0).",
                "missingInput": "ahIntent",
            })

    # ── 33(11) Permanent Transit Camp ──
    # Physical: road ≥ 12m, no DP reservation
    # Intent: transitCampIntent
    if road >= 12 and not has_reservation:
        if not getattr(data, "transit_camp_intent", None):
            eligible.append({
                "regulation": "Reg 33(11)",
                "title": "Permanent Transit Camp",
                "reason": f"Road width {road}m ≥ 12m, no DP reservation. "
                          "Developer can opt in by proposing PTC tenements for SRA (FSI up to 4.0).",
                "missingInput": "transitCampIntent",
            })

    # ── 33(12A) Contravening Structures in TP Scheme ──
    # Physical: any plot can be in a TP scheme area
    # Intent: tpScheme
    if not getattr(data, "tp_scheme", None):
        eligible.append({
            "regulation": "Reg 33(12A)",
            "title": "Contravening Structures in TP Scheme",
            "reason": "If plot is in a notified Town Planning Scheme area with contravening structures, "
                      "developer can apply under Reg 33(12A) (FSI up to 4.0).",
            "missingInput": "tpScheme",
        })

    # ── 33(13) IT Park / ITES / Data Centre ──
    # Physical: road ≥ 12m, zone R/C/Industrial
    # Intent: doiApproved
    if road >= 12 and any(z in zone for z in ("r", "c", "industrial")):
        if not getattr(data, "doi_approved", None):
            eligible.append({
                "regulation": "Reg 33(13)",
                "title": "IT Park / ITES / Data Centre",
                "reason": f"Road width {road}m ≥ 12m, zone '{zone.upper()}' is eligible. "
                          "Requires Directorate of Industries approval (FSI up to 5.0).",
                "missingInput": "doiApproved",
            })

    # ── 33(10) Slum Rehabilitation ──
    # Physical: any property in a slum area
    # Intent: slumDeclared + sraLoi
    if not getattr(data, "slum_declared", None):
        eligible.append({
            "regulation": "Reg 33(10)",
            "title": "Slum Rehabilitation (SRA)",
            "reason": "If area is declared slum under Maharashtra Slum Areas Act and SRA issues LOI, "
                      "slum rehabilitation scheme applies.",
            "missingInput": "slumDeclared",
        })

    # ── 33(5) MHADA Housing ──
    # Intent: mhadaLand
    if not getattr(data, "mhada_land", None):
        eligible.append({
            "regulation": "Reg 33(5)",
            "title": "MHADA Housing",
            "reason": "If land is owned by MHADA, special housing scheme applies (FSI 3.0–4.0).",
            "missingInput": "mhadaLand",
        })

    # ── 33(23) TOD — Transit Oriented Development ──
    # Intent: todZone
    if not getattr(data, "tod_zone", None):
        eligible.append({
            "regulation": "Reg 33(23)",
            "title": "TOD — Transit Oriented Development",
            "reason": "If plot is within 500m of a sanctioned Metro/Monorail station, "
                      "TOD FSI applies over and above principal FSI.",
            "missingInput": "todZone",
        })

    # ── 33(19) Commercial CBD ──
    # Physical: no DP reservation (except parking)
    # Intent: cbdMarked
    if not has_reservation and not getattr(data, "cbd_marked", None):
        eligible.append({
            "regulation": "Reg 33(19)",
            "title": "Commercial CBD / Commercial Zone",
            "reason": "If plot is marked as CBD in DP or is purely commercial in R/C zone, "
                      "additional FSI on premium (up to 5.0).",
            "missingInput": "cbdMarked",
        })

    return eligible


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
