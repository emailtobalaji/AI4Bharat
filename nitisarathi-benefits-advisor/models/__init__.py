"""
NitiSarathi Data Models
"""

from .family_graph import (
    Location,
    IncomeSource,
    Assets,
    Household,
    FamilyMember,
    FamilyGraph,
)
from .scheme import (
    Benefit,
    EligibilityRule,
    DocumentRequired,
    Application,
    Scheme,
)
from .eligibility_result import (
    MatchedScheme,
    NearMissScheme,
    IneligibleScheme,
    EligibilityResult,
)
from .roadmap import (
    OfficeContact,
    RoadmapStep,
    DocumentChecklistItem,
    DocumentChecklist,
    TotalBenefit,
    Roadmap,
)

__all__ = [
    # Family Graph
    "Location",
    "IncomeSource",
    "Assets",
    "Household",
    "FamilyMember",
    "FamilyGraph",
    # Scheme
    "Benefit",
    "EligibilityRule",
    "DocumentRequired",
    "Application",
    "Scheme",
    # Eligibility Result
    "MatchedScheme",
    "NearMissScheme",
    "IneligibleScheme",
    "EligibilityResult",
    # Roadmap
    "OfficeContact",
    "RoadmapStep",
    "DocumentChecklistItem",
    "DocumentChecklist",
    "TotalBenefit",
    "Roadmap",
]
