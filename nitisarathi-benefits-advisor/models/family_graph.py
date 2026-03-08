"""
Family Graph Data Models

Represents a family unit with members, location, household details,
and documents for eligibility assessment.
"""

from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field
import uuid


class Gender(str, Enum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"


class Relationship(str, Enum):
    SELF = "self"
    SPOUSE = "spouse"
    CHILD = "child"
    PARENT = "parent"
    SIBLING = "sibling"
    GRANDPARENT = "grandparent"
    GRANDCHILD = "grandchild"
    OTHER = "other"


class Education(str, Enum):
    ILLITERATE = "illiterate"
    PRIMARY = "primary"
    SECONDARY = "secondary"
    HIGHER_SECONDARY = "higher_secondary"
    GRADUATE = "graduate"
    POSTGRADUATE = "postgraduate"


class Occupation(str, Enum):
    FARMER = "farmer"
    AGRICULTURAL_LABORER = "agricultural_laborer"
    LABORER = "laborer"
    STUDENT = "student"
    UNEMPLOYED = "unemployed"
    EMPLOYED = "employed"
    SELF_EMPLOYED = "self_employed"
    HOMEMAKER = "homemaker"
    RETIRED = "retired"


class HousingType(str, Enum):
    KUCCHA = "kuccha"
    SEMI_PUCCA = "semi_pucca"
    PUCCA = "pucca"


class RationCardType(str, Enum):
    APL = "APL"
    BPL = "BPL"
    ANTYODAYA = "Antyodaya"
    NONE = "None"


class CasteCategory(str, Enum):
    GENERAL = "General"
    OBC = "OBC"
    SC = "SC"
    ST = "ST"


class IncomeFrequency(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    ANNUAL = "annual"


class Location(BaseModel):
    """Geographic location of the family."""
    state: str = Field(..., description="State name")
    district: str = Field(..., description="District name")
    block: Optional[str] = Field(None, description="Block/Tehsil name")
    village: Optional[str] = Field(None, description="Village name")
    pin_code: Optional[str] = Field(None, description="6-digit PIN code", pattern=r"^\d{6}$")
    is_rural: bool = Field(True, description="Rural or urban area")


class IncomeSource(BaseModel):
    """Single source of household income."""
    source: str = Field(..., description="Source type (agriculture, wage_labor, business, pension, etc.)")
    amount: float = Field(..., ge=0, description="Income amount in INR")
    frequency: IncomeFrequency = Field(IncomeFrequency.MONTHLY, description="Income frequency")

    def annual_amount(self) -> float:
        """Calculate annual income from this source."""
        multipliers = {
            IncomeFrequency.DAILY: 365,
            IncomeFrequency.WEEKLY: 52,
            IncomeFrequency.MONTHLY: 12,
            IncomeFrequency.ANNUAL: 1
        }
        return self.amount * multipliers[self.frequency]


class Assets(BaseModel):
    """Household assets."""
    land_acres: float = Field(0, ge=0, description="Total land owned in acres")
    irrigated_land_acres: float = Field(0, ge=0, description="Irrigated land in acres")
    livestock: list[str] = Field(default_factory=list, description="Types of livestock owned")
    vehicles: list[str] = Field(default_factory=list, description="Vehicles owned")
    housing_type: HousingType = Field(HousingType.KUCCHA, description="Type of house")
    electricity: bool = Field(False, description="Has electricity connection")
    toilet: bool = Field(False, description="Has toilet facility")
    drinking_water: bool = Field(True, description="Has drinking water access")


class Household(BaseModel):
    """Household economic and social details."""
    income_sources: list[IncomeSource] = Field(default_factory=list, description="All income sources")
    total_annual_income: float = Field(0, ge=0, description="Total annual income in INR")
    assets: Assets = Field(default_factory=Assets, description="Household assets")
    ration_card_type: RationCardType = Field(RationCardType.NONE, description="Type of ration card")
    caste_category: CasteCategory = Field(CasteCategory.GENERAL, description="Caste category")

    def calculate_total_income(self) -> float:
        """Calculate total annual income from all sources."""
        return sum(source.annual_amount() for source in self.income_sources)


class FamilyMember(BaseModel):
    """Individual family member."""
    member_id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="Unique member ID")
    name: str = Field(..., description="Full name")
    age: int = Field(..., ge=0, le=120, description="Age in years")
    gender: Gender = Field(..., description="Gender")
    relationship: Relationship = Field(..., description="Relationship to head of family")
    education: Optional[Education] = Field(None, description="Education level")
    occupation: Optional[Occupation] = Field(None, description="Current occupation")
    documents_held: list[str] = Field(default_factory=list, description="Documents this member has")
    disability: bool = Field(False, description="Has disability")
    disability_type: Optional[str] = Field(None, description="Type of disability if applicable")
    disability_percentage: Optional[int] = Field(None, ge=0, le=100, description="Disability percentage")
    is_pregnant: bool = Field(False, description="Currently pregnant (for women)")
    is_widow: bool = Field(False, description="Is widow (for women)")
    is_student: bool = Field(False, description="Currently studying")
    current_class: Optional[str] = Field(None, description="Current class/grade if student")
    bank_account: bool = Field(False, description="Has bank account")
    aadhaar_linked: bool = Field(False, description="Bank account linked to Aadhaar")

    def is_senior_citizen(self) -> bool:
        """Check if member is 60+ years old."""
        return self.age >= 60

    def is_minor(self) -> bool:
        """Check if member is under 18."""
        return self.age < 18

    def is_working_age(self) -> bool:
        """Check if member is between 18-60."""
        return 18 <= self.age < 60


class FamilyGraph(BaseModel):
    """Complete family unit representation."""
    family_id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="Unique family ID")
    session_id: Optional[str] = Field(None, description="Associated session ID")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.utcnow, description="Last update timestamp")
    location: Location = Field(..., description="Family location")
    members: list[FamilyMember] = Field(default_factory=list, description="All family members")
    household: Household = Field(default_factory=Household, description="Household details")

    def get_head(self) -> Optional[FamilyMember]:
        """Get head of family (relationship=self)."""
        for member in self.members:
            if member.relationship == Relationship.SELF:
                return member
        return self.members[0] if self.members else None

    def get_members_by_gender(self, gender: Gender) -> list[FamilyMember]:
        """Get all members of specified gender."""
        return [m for m in self.members if m.gender == gender]

    def get_senior_citizens(self) -> list[FamilyMember]:
        """Get all members 60+ years old."""
        return [m for m in self.members if m.is_senior_citizen()]

    def get_children(self) -> list[FamilyMember]:
        """Get all members under 18."""
        return [m for m in self.members if m.is_minor()]

    def get_students(self) -> list[FamilyMember]:
        """Get all student members."""
        return [m for m in self.members if m.is_student]

    def get_farmers(self) -> list[FamilyMember]:
        """Get all members who are farmers."""
        return [m for m in self.members if m.occupation in [Occupation.FARMER, Occupation.AGRICULTURAL_LABORER]]

    def get_women(self) -> list[FamilyMember]:
        """Get all female members."""
        return self.get_members_by_gender(Gender.FEMALE)

    def get_disabled_members(self) -> list[FamilyMember]:
        """Get all members with disability."""
        return [m for m in self.members if m.disability]

    def get_pregnant_women(self) -> list[FamilyMember]:
        """Get all pregnant women."""
        return [m for m in self.members if m.is_pregnant]

    def get_widows(self) -> list[FamilyMember]:
        """Get all widows."""
        return [m for m in self.members if m.is_widow]

    def is_bpl(self) -> bool:
        """Check if family has BPL ration card."""
        return self.household.ration_card_type in [RationCardType.BPL, RationCardType.ANTYODAYA]

    def is_sc_st(self) -> bool:
        """Check if family is SC or ST category."""
        return self.household.caste_category in [CasteCategory.SC, CasteCategory.ST]

    def has_land(self) -> bool:
        """Check if family owns land."""
        return self.household.assets.land_acres > 0

    def member_count(self) -> int:
        """Get total number of family members."""
        return len(self.members)

    def get_member_by_id(self, member_id: str) -> Optional[FamilyMember]:
        """Get member by ID."""
        for member in self.members:
            if member.member_id == member_id:
                return member
        return None
