"""
Eligibility Result Data Models

Represents results of eligibility checks including matched schemes,
near-misses, and ineligible schemes.
"""

from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class EligibilityMethod(str, Enum):
    CODE = "code"
    LLM = "llm"
    HYBRID = "hybrid"


class MatchedScheme(BaseModel):
    """A scheme the family member is eligible for."""
    scheme_id: str = Field(..., description="Scheme identifier")
    scheme_name: str = Field(..., description="Scheme name")
    scheme_name_hi: Optional[str] = Field(None, description="Hindi name")
    category: str = Field(..., description="Scheme category")
    matched_member_id: str = Field(..., description="ID of eligible member")
    matched_member_name: str = Field(..., description="Name of eligible member")
    benefit_amount: float = Field(0, description="Benefit amount in INR")
    benefit_type: str = Field("one_time", description="Type of benefit")
    benefit_frequency: Optional[str] = Field(None, description="Benefit frequency")
    eligibility_method: EligibilityMethod = Field(
        EligibilityMethod.CODE,
        description="How eligibility was determined"
    )
    eligibility_rationale: str = Field("", description="Explanation of why eligible")
    confidence: float = Field(1.0, ge=0, le=1, description="Confidence score (for LLM method)")
    documents_required: list[str] = Field(default_factory=list, description="Required documents")
    priority: str = Field("medium", description="Application priority (high/medium/low)")

    def annual_value(self) -> float:
        """Calculate annual benefit value."""
        if self.benefit_type in ["recurring_cash", "recurring"]:
            if self.benefit_frequency == "monthly":
                return self.benefit_amount * 12
            elif self.benefit_frequency == "quarterly":
                return self.benefit_amount * 4
            elif self.benefit_frequency == "yearly":
                return self.benefit_amount
        return self.benefit_amount


class NearMissScheme(BaseModel):
    """A scheme the family almost qualifies for."""
    scheme_id: str = Field(..., description="Scheme identifier")
    scheme_name: str = Field(..., description="Scheme name")
    scheme_name_hi: Optional[str] = Field(None, description="Hindi name")
    category: str = Field(..., description="Scheme category")
    potential_member_id: str = Field(..., description="ID of member who could qualify")
    potential_member_name: str = Field(..., description="Name of member")
    benefit_amount: float = Field(0, description="Potential benefit amount")
    missing_requirement: str = Field(..., description="What's missing for eligibility")
    missing_document: Optional[str] = Field(None, description="Missing document if applicable")
    how_to_qualify: str = Field("", description="Steps to become eligible")
    gap_severity: str = Field("medium", description="How far from qualifying (low/medium/high)")

    def is_document_gap(self) -> bool:
        """Check if gap is just a missing document."""
        return self.missing_document is not None


class IneligibleScheme(BaseModel):
    """A scheme the family is not eligible for."""
    scheme_id: str = Field(..., description="Scheme identifier")
    scheme_name: str = Field(..., description="Scheme name")
    category: str = Field(..., description="Scheme category")
    reason: str = Field(..., description="Reason for ineligibility")
    is_exclusion: bool = Field(False, description="Due to exclusion criteria")


class EligibilityResult(BaseModel):
    """Complete eligibility assessment result."""
    session_id: str = Field(..., description="Session identifier")
    evaluated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Evaluation timestamp"
    )
    total_schemes_evaluated: int = Field(0, description="Total schemes checked")
    eligible_schemes: list[MatchedScheme] = Field(
        default_factory=list,
        description="Schemes family is eligible for"
    )
    near_miss_schemes: list[NearMissScheme] = Field(
        default_factory=list,
        description="Schemes family almost qualifies for"
    )
    ineligible_schemes: list[IneligibleScheme] = Field(
        default_factory=list,
        description="Schemes family is not eligible for"
    )

    def eligible_count(self) -> int:
        """Get count of eligible schemes."""
        return len(self.eligible_schemes)

    def near_miss_count(self) -> int:
        """Get count of near-miss schemes."""
        return len(self.near_miss_schemes)

    def total_benefit_value(self) -> float:
        """Calculate total potential benefit from eligible schemes."""
        return sum(scheme.benefit_amount for scheme in self.eligible_schemes)

    def total_annual_benefit(self) -> float:
        """Calculate total annual benefit from eligible schemes."""
        return sum(scheme.annual_value() for scheme in self.eligible_schemes)

    def get_by_category(self, category: str) -> list[MatchedScheme]:
        """Get eligible schemes by category."""
        return [s for s in self.eligible_schemes if s.category == category]

    def get_by_member(self, member_id: str) -> list[MatchedScheme]:
        """Get eligible schemes for a specific member."""
        return [s for s in self.eligible_schemes if s.matched_member_id == member_id]

    def get_high_priority_schemes(self) -> list[MatchedScheme]:
        """Get high priority eligible schemes."""
        return [s for s in self.eligible_schemes if s.priority == "high"]

    def get_document_gaps(self) -> list[NearMissScheme]:
        """Get near-misses that are just missing documents."""
        return [s for s in self.near_miss_schemes if s.is_document_gap()]

    def has_zero_matches(self) -> bool:
        """Check if no schemes matched."""
        return len(self.eligible_schemes) == 0

    def summary(self) -> dict:
        """Get summary statistics."""
        return {
            "total_evaluated": self.total_schemes_evaluated,
            "eligible_count": self.eligible_count(),
            "near_miss_count": self.near_miss_count(),
            "ineligible_count": len(self.ineligible_schemes),
            "total_benefit": self.total_benefit_value(),
            "total_annual_benefit": self.total_annual_benefit(),
            "categories": list(set(s.category for s in self.eligible_schemes)),
            "document_gaps": len(self.get_document_gaps())
        }


def create_empty_result(session_id: str) -> EligibilityResult:
    """Create an empty eligibility result for error cases."""
    return EligibilityResult(
        session_id=session_id,
        total_schemes_evaluated=0,
        eligible_schemes=[],
        near_miss_schemes=[],
        ineligible_schemes=[]
    )
