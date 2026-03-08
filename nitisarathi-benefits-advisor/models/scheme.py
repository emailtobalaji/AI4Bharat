"""
Scheme Data Models

Represents government welfare schemes with eligibility rules,
benefits, and application details.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field


class BenefitType(str, Enum):
    ONE_TIME_CASH = "one_time_cash"
    RECURRING_CASH = "recurring_cash"
    IN_KIND = "in_kind"
    LOAN = "loan"
    INSURANCE = "insurance"
    SUBSIDY = "subsidy"


class BenefitFrequency(str, Enum):
    ONE_TIME = "one_time"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    YEARLY = "yearly"


class SchemeCategory(str, Enum):
    AGRICULTURE = "agriculture"
    HEALTH = "health"
    EDUCATION = "education"
    PENSION = "pension"
    WOMEN = "women"
    HOUSING = "housing"
    EMPLOYMENT = "employment"
    SOCIAL_SECURITY = "social_security"


class SchemeLevel(str, Enum):
    CENTRAL = "central"
    STATE = "state"


class RuleOperator(str, Enum):
    EQUALS = "=="
    NOT_EQUALS = "!="
    GREATER_THAN = ">"
    GREATER_EQUAL = ">="
    LESS_THAN = "<"
    LESS_EQUAL = "<="
    IN = "in"
    NOT_IN = "not_in"
    CONTAINS = "contains"
    NOT_CONTAINS = "not_contains"


class Benefit(BaseModel):
    """Scheme benefit details."""
    type: BenefitType = Field(..., description="Type of benefit")
    amount: float = Field(0, ge=0, description="Benefit amount in INR")
    amount_max: Optional[float] = Field(None, description="Maximum amount if variable")
    frequency: BenefitFrequency = Field(BenefitFrequency.ONE_TIME, description="Benefit frequency")
    installments: Optional[int] = Field(None, description="Number of installments")
    description: str = Field("", description="Human-readable benefit description")

    def annual_value(self) -> float:
        """Calculate annual benefit value."""
        if self.type == BenefitType.ONE_TIME_CASH:
            return self.amount
        elif self.frequency == BenefitFrequency.MONTHLY:
            return self.amount * 12
        elif self.frequency == BenefitFrequency.QUARTERLY:
            return self.amount * 4
        elif self.frequency == BenefitFrequency.YEARLY:
            return self.amount
        return self.amount


class EligibilityRule(BaseModel):
    """Single eligibility criterion."""
    field: str = Field(..., description="Field path (e.g., 'member.age', 'household.income')")
    operator: str = Field(..., description="Comparison operator")
    value: Any = Field(..., description="Value to compare against")
    weight: float = Field(1.0, ge=0, le=1, description="Rule weight for soft rules")
    is_hard_rule: bool = Field(True, description="Hard rule must pass, soft rules are weighted")

    def evaluate(self, data: dict) -> bool:
        """
        Evaluate rule against provided data.

        Args:
            data: Dict with 'member' and 'household' keys

        Returns:
            True if rule passes, False otherwise
        """
        # Navigate to field value
        try:
            field_value = self._get_field_value(data, self.field)
        except (KeyError, TypeError):
            return False

        # Apply operator
        op = self.operator.lower()

        if op in ["==", "equals"]:
            return field_value == self.value
        elif op in ["!=", "not_equals"]:
            return field_value != self.value
        elif op in [">", "greater_than"]:
            return field_value > self.value
        elif op in [">=", "greater_equal"]:
            return field_value >= self.value
        elif op in ["<", "less_than"]:
            return field_value < self.value
        elif op in ["<=", "less_equal"]:
            return field_value <= self.value
        elif op == "in":
            return field_value in self.value
        elif op == "not_in":
            return field_value not in self.value
        elif op == "contains":
            if isinstance(field_value, (list, tuple)):
                return self.value in field_value
            return self.value in str(field_value)
        elif op == "not_contains":
            if isinstance(field_value, (list, tuple)):
                return self.value not in field_value
            return self.value not in str(field_value)

        return False

    def _get_field_value(self, data: dict, field_path: str) -> Any:
        """Navigate nested dict to get field value."""
        parts = field_path.split(".")
        current = data

        for part in parts:
            if isinstance(current, dict):
                current = current[part]
            elif hasattr(current, part):
                current = getattr(current, part)
            else:
                raise KeyError(f"Field not found: {part}")

        return current


class DocumentRequired(BaseModel):
    """Required document for scheme application."""
    doc_type: str = Field(..., description="Document type identifier")
    name: Optional[str] = Field(None, description="Human-readable document name")
    mandatory: bool = Field(True, description="Whether document is mandatory")
    description: Optional[str] = Field(None, description="Additional details")


class Application(BaseModel):
    """Scheme application details."""
    portal: Optional[str] = Field(None, description="Online application portal URL")
    offline_office: Optional[str] = Field(None, description="Offline application office")
    process: Optional[str] = Field(None, description="Application process description")
    deadline: Optional[str] = Field(None, description="Application deadline")
    processing_time: Optional[str] = Field(None, description="Expected processing time")


class Scheme(BaseModel):
    """Complete government scheme representation."""
    scheme_id: str = Field(..., description="Unique scheme identifier")
    name: str = Field(..., description="Scheme name in English")
    full_name: Optional[str] = Field(None, description="Full official name")
    name_hi: Optional[str] = Field(None, description="Scheme name in Hindi")
    name_mr: Optional[str] = Field(None, description="Scheme name in Marathi")
    category: SchemeCategory = Field(..., description="Scheme category")
    ministry: Optional[str] = Field(None, description="Implementing ministry")
    level: SchemeLevel = Field(SchemeLevel.CENTRAL, description="Central or state scheme")
    state: Optional[str] = Field(None, description="State for state-level schemes")
    description: Optional[str] = Field(None, description="Scheme description")

    benefit: Benefit = Field(..., description="Benefit details")

    eligibility: Optional[dict] = Field(None, description="Raw eligibility data")
    eligibility_code: Optional[str] = Field(None, description="Python code for eligibility check")

    documents_required: list[DocumentRequired] = Field(
        default_factory=list,
        description="Required documents"
    )

    application: Optional[Application] = Field(None, description="Application details")

    stacks_with: list[str] = Field(default_factory=list, description="Compatible scheme IDs")
    conflicts_with: list[str] = Field(default_factory=list, description="Conflicting scheme IDs")
    prerequisites: list[str] = Field(default_factory=list, description="Prerequisite scheme IDs")

    source_url: Optional[str] = Field(None, description="Official scheme page URL")
    last_updated: Optional[datetime] = Field(None, description="Last update timestamp")

    def get_hard_rules(self) -> list[dict]:
        """Get hard eligibility rules."""
        if not self.eligibility:
            return []
        return self.eligibility.get("hard_rules", [])

    def get_soft_rules(self) -> list[dict]:
        """Get soft eligibility rules."""
        if not self.eligibility:
            return []
        return self.eligibility.get("soft_rules", [])

    def get_exclusions(self) -> list[str]:
        """Get exclusion criteria."""
        if not self.eligibility:
            return []
        return self.eligibility.get("exclusions", [])

    def get_mandatory_documents(self) -> list[str]:
        """Get list of mandatory document types."""
        return [doc.doc_type for doc in self.documents_required if doc.mandatory]

    def get_localized_name(self, language: str = "en") -> str:
        """Get scheme name in specified language."""
        if language == "hi" and self.name_hi:
            return self.name_hi
        elif language == "mr" and self.name_mr:
            return self.name_mr
        return self.name

    def annual_benefit_value(self) -> float:
        """Get annual benefit value."""
        return self.benefit.annual_value()

    @classmethod
    def from_json(cls, data: dict) -> "Scheme":
        """Create Scheme from JSON data (handles nested structures)."""
        # Parse benefit
        benefit_data = data.get("benefit", {})
        benefit = Benefit(
            type=benefit_data.get("type", "one_time_cash"),
            amount=benefit_data.get("amount", 0),
            amount_max=benefit_data.get("amount_max"),
            frequency=benefit_data.get("frequency", "one_time"),
            installments=benefit_data.get("installments"),
            description=benefit_data.get("description", "")
        )

        # Parse documents
        docs_data = data.get("documents_required", [])
        documents = [
            DocumentRequired(
                doc_type=doc.get("doc_type", ""),
                name=doc.get("name"),
                mandatory=doc.get("mandatory", True),
                description=doc.get("description")
            )
            for doc in docs_data
        ]

        # Parse application
        app_data = data.get("application", {})
        application = Application(
            portal=app_data.get("portal"),
            offline_office=app_data.get("offline_office"),
            process=app_data.get("process"),
            deadline=app_data.get("deadline")
        ) if app_data else None

        return cls(
            scheme_id=data.get("scheme_id", ""),
            name=data.get("name", ""),
            full_name=data.get("full_name"),
            name_hi=data.get("name_hi"),
            name_mr=data.get("name_mr"),
            category=data.get("category", "social_security"),
            ministry=data.get("ministry"),
            level=data.get("level", "central"),
            state=data.get("state"),
            description=data.get("description"),
            benefit=benefit,
            eligibility=data.get("eligibility"),
            eligibility_code=data.get("eligibility_code"),
            documents_required=documents,
            application=application,
            stacks_with=data.get("stacks_with", []),
            conflicts_with=data.get("conflicts_with", []),
            prerequisites=data.get("prerequisites", []),
            source_url=data.get("source_url"),
            last_updated=data.get("last_updated")
        )
