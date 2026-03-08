"""
Roadmap Data Models

Represents the optimized application roadmap with sequenced steps,
document checklists, and benefit calculations.
"""

from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class Priority(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class DocumentStatus(str, Enum):
    HELD = "held"
    MISSING = "missing"
    EXPIRED = "expired"
    PENDING = "pending"


class ValidationStatus(str, Enum):
    VALID = "valid"
    INVALID = "invalid"
    NOT_CHECKED = "not_checked"


class OfficeContact(BaseModel):
    """Contact details for application office."""
    name: Optional[str] = Field(None, description="Office name")
    phone: Optional[str] = Field(None, description="Phone number")
    email: Optional[str] = Field(None, description="Email address")
    address: Optional[str] = Field(None, description="Physical address")
    hours: Optional[str] = Field(None, description="Working hours")


class RoadmapStep(BaseModel):
    """Single step in the application roadmap."""
    step_number: int = Field(..., ge=1, description="Step sequence number")
    scheme_id: str = Field(..., description="Scheme identifier")
    scheme_name: str = Field(..., description="Scheme name")
    scheme_name_hi: Optional[str] = Field(None, description="Hindi name")
    category: str = Field(..., description="Scheme category")
    applicant_member_id: str = Field(..., description="Applying member's ID")
    applicant_name: str = Field(..., description="Applying member's name")
    benefit_amount: float = Field(0, ge=0, description="Benefit amount in INR")
    benefit_type: str = Field("one_time", description="Type of benefit")
    benefit_frequency: Optional[str] = Field(None, description="Frequency for recurring")
    deadline: Optional[str] = Field(None, description="Application deadline")
    priority: Priority = Field(Priority.MEDIUM, description="Application priority")
    office_location: Optional[str] = Field(None, description="Where to apply")
    office_contact: Optional[OfficeContact] = Field(None, description="Office contact details")
    portal_url: Optional[str] = Field(None, description="Online application URL")
    required_documents: list[str] = Field(default_factory=list, description="Required documents")
    prerequisite_of: list[str] = Field(
        default_factory=list,
        description="Scheme IDs that depend on this"
    )
    depends_on: list[str] = Field(
        default_factory=list,
        description="Scheme IDs this depends on"
    )
    estimated_processing_time: Optional[str] = Field(None, description="Expected processing time")
    notes: Optional[str] = Field(None, description="Additional instructions")

    def is_online_available(self) -> bool:
        """Check if online application is available."""
        return self.portal_url is not None

    def has_deadline(self) -> bool:
        """Check if scheme has a deadline."""
        return self.deadline is not None and self.deadline != "ongoing"


class DocumentChecklistItem(BaseModel):
    """Single document in the checklist."""
    document_type: str = Field(..., description="Document type identifier")
    document_name: str = Field(..., description="Human-readable name")
    document_name_hi: Optional[str] = Field(None, description="Hindi name")
    required_for_schemes: list[str] = Field(
        default_factory=list,
        description="Scheme IDs requiring this document"
    )
    held_by_member_id: Optional[str] = Field(None, description="Member who has this document")
    held_by_member_name: Optional[str] = Field(None, description="Name of member")
    status: DocumentStatus = Field(DocumentStatus.MISSING, description="Document status")
    where_to_obtain: Optional[str] = Field(None, description="Where to get if missing")
    issuing_authority: Optional[str] = Field(None, description="Document issuing authority")
    typical_processing_time: Optional[str] = Field(None, description="Time to obtain")
    cost: float = Field(0, ge=0, description="Cost to obtain in INR")
    validation_status: ValidationStatus = Field(
        ValidationStatus.NOT_CHECKED,
        description="Validation status"
    )
    validation_notes: Optional[str] = Field(None, description="Validation issues if any")
    priority: Priority = Field(Priority.MEDIUM, description="Priority to obtain")

    def is_held(self) -> bool:
        """Check if document is held by family."""
        return self.status == DocumentStatus.HELD

    def is_missing(self) -> bool:
        """Check if document needs to be obtained."""
        return self.status in [DocumentStatus.MISSING, DocumentStatus.EXPIRED]

    def schemes_blocked(self) -> int:
        """Get number of schemes blocked by this missing document."""
        return len(self.required_for_schemes) if self.is_missing() else 0


class DocumentChecklist(BaseModel):
    """Complete document checklist for all schemes."""
    documents: list[DocumentChecklistItem] = Field(
        default_factory=list,
        description="All documents"
    )
    total_documents_needed: int = Field(0, description="Total unique documents required")
    documents_already_held: int = Field(0, description="Documents family already has")
    documents_to_obtain: int = Field(0, description="Documents to be obtained")
    estimated_total_cost: float = Field(0, description="Total cost to obtain missing docs")

    def get_missing_documents(self) -> list[DocumentChecklistItem]:
        """Get all missing documents."""
        return [d for d in self.documents if d.is_missing()]

    def get_held_documents(self) -> list[DocumentChecklistItem]:
        """Get all held documents."""
        return [d for d in self.documents if d.is_held()]

    def get_high_priority_missing(self) -> list[DocumentChecklistItem]:
        """Get high priority missing documents."""
        return [d for d in self.documents if d.is_missing() and d.priority == Priority.HIGH]

    def get_documents_for_scheme(self, scheme_id: str) -> list[DocumentChecklistItem]:
        """Get documents required for a specific scheme."""
        return [d for d in self.documents if scheme_id in d.required_for_schemes]

    def completion_percentage(self) -> float:
        """Calculate document completion percentage."""
        if self.total_documents_needed == 0:
            return 100.0
        return (self.documents_already_held / self.total_documents_needed) * 100


class TotalBenefit(BaseModel):
    """Aggregated benefit calculation."""
    one_time: float = Field(0, ge=0, description="Total one-time benefits in INR")
    annual_recurring: float = Field(0, ge=0, description="Total annual recurring benefits")
    in_kind_equivalent: float = Field(0, ge=0, description="Estimated value of in-kind benefits")
    grand_total: float = Field(0, ge=0, description="Grand total benefit value")
    breakdown_by_category: dict[str, float] = Field(
        default_factory=dict,
        description="Benefits broken down by category"
    )
    breakdown_by_member: dict[str, float] = Field(
        default_factory=dict,
        description="Benefits broken down by member"
    )

    def calculate_grand_total(self) -> float:
        """Calculate grand total from components."""
        return self.one_time + self.annual_recurring + self.in_kind_equivalent

    def formatted_grand_total(self) -> str:
        """Get formatted grand total string."""
        return f"Rs {self.grand_total:,.0f}"


class Roadmap(BaseModel):
    """Complete optimized roadmap for scheme applications."""
    session_id: str = Field(..., description="Session identifier")
    generated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Generation timestamp"
    )
    family_name: Optional[str] = Field(None, description="Family name for display")
    location_summary: Optional[str] = Field(None, description="Location summary")
    total_benefit: TotalBenefit = Field(
        default_factory=TotalBenefit,
        description="Total benefit calculations"
    )
    steps: list[RoadmapStep] = Field(
        default_factory=list,
        description="Sequenced application steps"
    )
    document_checklist: DocumentChecklist = Field(
        default_factory=DocumentChecklist,
        description="Document requirements"
    )
    stacks_identified: list[dict] = Field(
        default_factory=list,
        description="Scheme stacking opportunities"
    )
    conflicts_detected: list[dict] = Field(
        default_factory=list,
        description="Scheme conflicts to avoid"
    )
    estimated_completion_time: Optional[str] = Field(
        None,
        description="Estimated time to complete all applications"
    )

    def step_count(self) -> int:
        """Get total number of steps."""
        return len(self.steps)

    def get_steps_by_priority(self, priority: Priority) -> list[RoadmapStep]:
        """Get steps filtered by priority."""
        return [s for s in self.steps if s.priority == priority]

    def get_high_priority_steps(self) -> list[RoadmapStep]:
        """Get high priority steps."""
        return self.get_steps_by_priority(Priority.HIGH)

    def get_steps_by_category(self, category: str) -> list[RoadmapStep]:
        """Get steps filtered by category."""
        return [s for s in self.steps if s.category == category]

    def get_steps_by_member(self, member_id: str) -> list[RoadmapStep]:
        """Get steps for a specific applicant."""
        return [s for s in self.steps if s.applicant_member_id == member_id]

    def get_steps_with_deadlines(self) -> list[RoadmapStep]:
        """Get steps that have deadlines."""
        return [s for s in self.steps if s.has_deadline()]

    def get_online_applications(self) -> list[RoadmapStep]:
        """Get steps that can be done online."""
        return [s for s in self.steps if s.is_online_available()]

    def schemes_by_office(self) -> dict[str, list[RoadmapStep]]:
        """Group steps by office location for efficient visits."""
        result: dict[str, list[RoadmapStep]] = {}
        for step in self.steps:
            office = step.office_location or "Unknown"
            if office not in result:
                result[office] = []
            result[office].append(step)
        return result

    def summary(self) -> dict:
        """Get roadmap summary."""
        return {
            "total_steps": self.step_count(),
            "high_priority_steps": len(self.get_high_priority_steps()),
            "total_benefit": self.total_benefit.grand_total,
            "documents_needed": self.document_checklist.total_documents_needed,
            "documents_held": self.document_checklist.documents_already_held,
            "documents_missing": self.document_checklist.documents_to_obtain,
            "stacks_count": len(self.stacks_identified),
            "conflicts_count": len(self.conflicts_detected),
            "online_applications": len(self.get_online_applications()),
            "urgent_deadlines": len(self.get_steps_with_deadlines())
        }


def create_empty_roadmap(session_id: str) -> Roadmap:
    """Create an empty roadmap for error cases."""
    return Roadmap(
        session_id=session_id,
        total_benefit=TotalBenefit(),
        steps=[],
        document_checklist=DocumentChecklist()
    )
