"""Request/Response schemas for DCPR Agent."""

import re
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class BuildingAge(str, Enum):
    """Validated building age categories — critical for Reg 33 eligibility."""
    PRE_1969 = "Pre-1969"                # Triggers 33(7) cessed Island City
    BETWEEN_1969_2000 = "1969-2000"      # May trigger 33(7A), 33(7B) if ≥30 yrs
    POST_2000 = "Post-2000"             # Generally no age-based Reg 33
    OVER_30_YEARS = "30+ years"          # Triggers 33(7B), 33(9)
    NEW_CONSTRUCTION = "New construction" # No existing building — greenfield


class BuildingType(str, Enum):
    """Validated building type — determines which Reg 33 path to check."""
    COOP_SOCIETY = "Co-op housing society"       # → 33(7B) path
    TENANT_OCCUPIED = "Tenant-occupied"           # → 33(7), 33(7A) path
    STANDALONE_NEW = "Standalone/new build"       # → no redevelopment regs
    MHADA_COLONY = "MHADA colony"                # → 33(5) path
    GOVERNMENT_PSU = "Government/PSU"             # → 33(3) path
    CHAWL = "Chawl"                              # → 33(7), 33(9) path
    CESSED_BUILDING = "Cessed building"           # → 33(7) path explicitly


def _normalize_building_age(raw: str) -> str:
    """Map free-text building age to the closest BuildingAge enum value.

    Handles inputs like '20 years', '45 years', 'before 1969', 'new', etc.
    """
    if isinstance(raw, BuildingAge):
        return raw.value
    s = str(raw).strip().lower()

    # Direct enum matches (case-insensitive)
    for member in BuildingAge:
        if s == member.value.lower():
            return member.value

    # Pattern: "N years" or "N+ years" or just a number
    m = re.search(r"(\d+)", s)
    if m:
        years = int(m.group(1))
        if years >= 57:        # 2026 − 1969 = 57 → pre-1969 era
            return BuildingAge.PRE_1969.value
        elif years >= 30:
            return BuildingAge.OVER_30_YEARS.value
        elif years >= 26:      # 2026 − 2000 = 26 → built 1969-2000 era
            return BuildingAge.BETWEEN_1969_2000.value
        elif years >= 1:
            return BuildingAge.POST_2000.value
        else:
            return BuildingAge.NEW_CONSTRUCTION.value

    # Keyword matching
    if any(k in s for k in ["pre-1969", "pre 1969", "before 1969", "cessed"]):
        return BuildingAge.PRE_1969.value
    if any(k in s for k in ["new", "greenfield", "vacant", "empty plot", "no building"]):
        return BuildingAge.NEW_CONSTRUCTION.value
    if any(k in s for k in ["30+", "30 plus", "old", "very old"]):
        return BuildingAge.OVER_30_YEARS.value

    # Default: if we can't parse it, pass through and let Pydantic error
    return raw


def _normalize_building_type(raw: str) -> str:
    """Map free-text building type to the closest BuildingType enum value."""
    if isinstance(raw, BuildingType):
        return raw.value
    s = str(raw).strip().lower()

    # Direct enum matches
    for member in BuildingType:
        if s == member.value.lower():
            return member.value

    # Keyword matching
    if any(k in s for k in ["co-op", "coop", "cooperative", "society", "housing society"]):
        return BuildingType.COOP_SOCIETY.value
    if any(k in s for k in ["tenant", "tenanted", "landlord"]):
        return BuildingType.TENANT_OCCUPIED.value
    if any(k in s for k in ["mhada"]):
        return BuildingType.MHADA_COLONY.value
    if any(k in s for k in ["govt", "government", "psu", "mcgm", "bmc"]):
        return BuildingType.GOVERNMENT_PSU.value
    if any(k in s for k in ["chawl"]):
        return BuildingType.CHAWL.value
    if any(k in s for k in ["cessed"]):
        return BuildingType.CESSED_BUILDING.value
    if any(k in s for k in ["new", "standalone", "greenfield", "fresh", "independent"]):
        return BuildingType.STANDALONE_NEW.value

    return raw


class PropertyInput(BaseModel):
    """Input property data for regulation analysis.

    Required fields are the minimum needed for a meaningful analysis.
    Optional fields refine the result — the more you provide, the more accurate.
    """

    # ── REQUIRED (without these, no analysis is possible) ────────────────
    property_type: str = Field(
        alias="propertyType",
        description="Proposed use: Residential, Commercial, Mixed use, Industrial, "
        "Residential hotel, Religious building, Hospital/School/Institutional, "
        "Govt/MCGM/PSU office, IT Park/ITES/Data Centre, MHADA scheme, SRA/Slum Rehab",
    )
    plot_sqm: float = Field(
        alias="plotSqm",
        gt=0,
        description="Gross plot area in square metres",
    )
    location: str = Field(
        description="'Island City' or 'Suburbs / Extended Suburbs'",
    )
    zone: str = Field(
        description="DP zone: R1, R2, C1, C2, CBD, Industrial, Gaothan/Koliwada/Adiwasi",
    )
    road_width: float = Field(
        alias="roadWidth",
        gt=0,
        description="Width of the widest abutting road in metres",
    )

    # ── MANDATORY (these directly determine Reg 33 eligibility) ──────────
    building_age: BuildingAge = Field(
        alias="buildingAge",
        description="MANDATORY. Building age category — directly determines eligibility "
        "for Reg 33(7) [Pre-1969], 33(7B) [30+ years], 33(9) [30+ years]. "
        "Values: Pre-1969, 1969-2000, Post-2000, 30+ years, New construction. "
        "Also accepts raw years like '20 years', '45 years' which get auto-mapped.",
    )
    building_type: BuildingType = Field(
        default=BuildingType.STANDALONE_NEW,
        alias="buildingType",
        description="Building type — determines redevelopment regulation path. "
        "Values: Co-op housing society, Tenant-occupied, Standalone/new build, "
        "MHADA colony, Government/PSU, Chawl, Cessed building. "
        "Defaults to 'Standalone/new build' if not provided.",
    )

    @field_validator("building_age", mode="before")
    @classmethod
    def normalize_age(cls, v):
        return _normalize_building_age(v)

    @field_validator("building_type", mode="before")
    @classmethod
    def normalize_type(cls, v):
        return _normalize_building_type(v)
    ward: str | None = Field(default=None, description="BMC ward code, e.g. K/E, D, A, M/East")
    owner_type: str | None = Field(
        default=None,
        alias="ownerType",
        description="Private, Government, MCGM, PSU, MHADA, Public Trust, Co-op Society",
    )
    consent_percentage: float | None = Field(
        default=None,
        alias="consentPercentage",
        ge=0, le=100,
        description="Percentage of occupier/member consent obtained (needed for 33(7)=51%, 33(10)=51%, 33(6)=70%)",
    )

    # ── LAYER 1 INPUTS ───────────────────────────────────────────────────
    dp_road: bool | None = Field(
        default=None,
        alias="dpRoad",
        description="Does a DP road / RL (road line) cut into or along the plot boundary?",
    )
    dp_reservation: str | None = Field(
        default=None,
        alias="dpReservation",
        description="DP reservation type if any: school, garden, hospital, parking, other, or null",
    )

    # ── LAYER 2 (REG 33) INPUTS ─────────────────────────────────────────
    cessed: bool | None = Field(
        default=None,
        description="Is the building cessed (registered under MHAD Act 1976)?",
    )
    mcgm_unsafe: bool | None = Field(
        default=None,
        alias="mcgmUnsafe",
        description="Has MCGM issued an unsafe/dangerous building order?",
    )
    sra_loi: bool | None = Field(
        default=None,
        alias="sraLoi",
        description="Has SRA issued a Letter of Intent?",
    )
    mhada_land: bool | None = Field(
        default=None,
        alias="mhadaLand",
        description="Is the land owned by MHADA?",
    )
    tod_zone: bool | None = Field(
        default=None,
        alias="todZone",
        description="Is the plot within 500m of a sanctioned Metro/Monorail station?",
    )
    cluster: bool | None = Field(
        default=None,
        description="Is this a cluster development with multiple buildings?",
    )
    demolished: bool | None = Field(
        default=None,
        description="Was the building demolished by fire/collapse/MCGM order?",
    )
    ah_intent: bool | None = Field(
        default=None,
        alias="ahIntent",
        description="Does the developer intend affordable housing under Reg 33(20B)?",
    )
    tdr_available: bool | None = Field(
        default=None,
        alias="tdrAvailable",
        description="Are TDR certificates available for loading?",
    )
    heritage_grade: str | None = Field(
        default=None,
        alias="heritageGrade",
        description="Heritage listing: None, Grade I, Grade II/III",
    )

    # ── ADDITIONAL REG 33 SPECIFIC INPUTS ────────────────────────────────
    religious_trust: bool | None = Field(
        default=None,
        alias="religiousTrust",
        description="Is plot owned by a registered public trust with authorised religious use? (for Reg 33(1))",
    )
    staff_quarters: bool | None = Field(
        default=None,
        alias="staffQuarters",
        description="Is this a staff quarters project on govt/private land? (for Reg 33(3A/3B))",
    )
    tp_scheme: bool | None = Field(
        default=None,
        alias="tpScheme",
        description="Is plot in a notified Town Planning Scheme area? (for Reg 33(12A))",
    )
    gaothan: bool | None = Field(
        default=None,
        description="Is plot within notified Gaothan/Koliwada/Adiwasi Pada boundary? (for Reg 33(16))",
    )
    cbd_marked: bool | None = Field(
        default=None,
        alias="cbdMarked",
        description="Is plot marked as CBD in DP or purely commercial in R/C zone? (for Reg 33(19))",
    )
    transit_camp_intent: bool | None = Field(
        default=None,
        alias="transitCampIntent",
        description="Developer proposes Permanent Transit Camp tenements for SRA? (for Reg 33(11))",
    )
    slum_declared: bool | None = Field(
        default=None,
        alias="slumDeclared",
        description="Has area been declared slum under Maharashtra Slum Areas Act? (for Reg 33(10))",
    )
    doi_approved: bool | None = Field(
        default=None,
        alias="doiApproved",
        description="Directorate of Industries approval for IT/ITES/Data Centre? (for Reg 33(13))",
    )

    # ── ADDITIONAL CONTEXT ───────────────────────────────────────────────
    additional_notes: str | None = Field(
        default=None,
        alias="additionalNotes",
        description="Free text for special circumstances — TP scheme, IT Park approval, etc.",
    )

    @model_validator(mode="after")
    def validate_age_conditions(self):
        """Cross-validate building_age against building_type for consistency."""
        # Pre-1969 buildings should typically be cessed or tenant-occupied
        if self.building_age == BuildingAge.PRE_1969 and self.location:
            if "Island" in self.location and self.cessed is None:
                # Flag that cessed status should be provided for pre-1969 Island City
                pass  # Handled in missingData by the LLM
        # 30+ year co-op society → strong candidate for 33(7B)
        if self.building_age == BuildingAge.OVER_30_YEARS:
            if self.building_type == BuildingType.COOP_SOCIETY and self.consent_percentage is None:
                pass  # LLM should flag consent_percentage as missing
        return self

    # ── DATA FROM OTHER MICROSERVICES (auto-filled by orchestrator) ──────
    dp_remarks: dict | None = Field(
        default=None,
        alias="dpRemarks",
        description="Output from DP Remarks service (zone_code, road_width_m, reservations, etc.)",
    )
    aviation_height: dict | None = Field(
        default=None,
        alias="aviationHeight",
        description="Output from Aviation Height service (max_height_m, max_floors, aai_zone)",
    )
    ready_reckoner: dict | None = Field(
        default=None,
        alias="readyReckoner",
        description="Output from Ready Reckoner service (rr_rates, sale_rates, etc.)",
    )

    model_config = {"populate_by_name": True}


class RegulationItem(BaseModel):
    regulation: str
    title: str
    applies: bool
    reason: str
    effect: str | None = None


class Layer2Base(BaseModel):
    regulation: str
    title: str
    applies: bool
    reason: str
    baseFSI: float | None = None
    additionalFSI: float | None = None
    tdrCeiling: float | None = None
    totalPermissible: float | None = None
    fungiblePct: str | None = None


class Reg33Result(BaseModel):
    triggered: bool
    regulation: str | None = None
    title: str | None = None
    reason: str
    fsi: float | None = None
    conditions: list[str] = []
    checkedAndRejected: list[dict] = []


class FSIComponent(BaseModel):
    value: float | None = None
    regulation: str | None = None
    formula: str | None = None
    remarks: str | None = None
    pct: str | None = None
    freeComponent: str | None = None
    paidComponent: str | None = None


class FSIBreakdown(BaseModel):
    baseFSI: FSIComponent | None = None
    fungibleFSI: FSIComponent | None = None
    govFSI: FSIComponent | None = None
    tdrCeiling: FSIComponent | None = None
    totalPermissible: float | None = None


class EligibleReg33Item(BaseModel):
    """A Reg 33 clause the property is physically eligible for."""
    regulation: str
    title: str
    reason: str
    missingInput: str | None = None  # The intent flag needed to fully activate


class RegulationAnalysis(BaseModel):
    """Full 3-layer regulation analysis output."""
    summary: str
    netPlotArea: float | None = None
    layer1: list[RegulationItem]
    fsiBreakdown: FSIBreakdown | None = None
    layer2Base: list[Layer2Base]
    layer2Reg33: Reg33Result
    eligibleReg33: list[EligibleReg33Item] = []
    layer3: list[RegulationItem]
    missingData: list[str] = []
    warnings: list[str] = []
    processingTimeMs: int = 0
