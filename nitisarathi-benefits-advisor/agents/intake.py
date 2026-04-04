"""
Intake Agent

Collects family profile information through structured conversation
with chain-of-thought prompting and multilingual support.
"""

import json
import logging
import re
from difflib import get_close_matches
from typing import Any, Dict, List, Optional, Tuple

from agents.contracts import AgentResponse, AgentStatus, IntakeStage, ProfileData
from agents.prompts.intake import (
    CASTE_CATEGORY_MAPPING,
    HOUSING_TYPE_MAPPING,
    INTAKE_EXTRACTION_PROMPT,
    INTAKE_LANGUAGE_DETECTION_PROMPT,
    INTAKE_QUESTIONS,
    INTAKE_SYSTEM_PROMPT,
    NUMBER_WORDS,
    OCCUPATION_MAPPING,
    RATION_CARD_MAPPING,
    STATE_MAPPING,
)
from utils.bedrock_client import invoke_with_json_output

logger = logging.getLogger(__name__)

# Category keywords for intent detection (housing, education, health, agriculture, pension)
CATEGORY_KEYWORDS = {
    "housing": [
        "housing", "house", "home", "ghar", "makaan", "awas", "rent",
        "किराया", "घर", "मकान", "आवास", "रहने"
    ],
    "education": [
        "education", "school", "college", "padhai", "scholarship",
        "पढ़ाई", "स्कूल", "कॉलेज", "शिक्षा", "छात्रवृत्ति"
    ],
    "health": [
        "health", "medical", "hospital", "swasthya", "bimar", "ilaj",
        "स्वास्थ्य", "अस्पताल", "इलाज", "बीमार", "दवाई"
    ],
    "agriculture": [
        "farm", "farmer", "kisan", "krishi", "kheti", "fasal",
        "खेती", "किसान", "फसल", "कृषि", "जमीन"
    ],
    "pension": [
        "pension", "old age", "vridha", "budhapa", "retirement",
        "वृद्धा", "बुढ़ापा", "पेंशन", "वृद्धावस्था"
    ],
}

# Mapping of relationship keywords to (relationship, gender) tuples
RELATIONSHIP_MAP = {
    'wife': ('wife', 'female'),
    'husband': ('husband', 'male'),
    'son': ('son', 'male'),
    'daughter': ('daughter', 'female'),
    'mother': ('mother', 'female'),
    'father': ('father', 'male'),
    'sister': ('sister', 'female'),
    'brother': ('brother', 'male'),
    'patni': ('wife', 'female'),
    'pati': ('husband', 'male'),
    'beta': ('son', 'male'),
    'beti': ('daughter', 'female'),
    'maa': ('mother', 'female'),
    'mata': ('mother', 'female'),
    'papa': ('father', 'male'),
    'pita': ('father', 'male'),
    'bhai': ('brother', 'male'),
    'behen': ('sister', 'female'),
}


class IntakeAgent:
    """
    Intake Agent for collecting family profile through structured conversation.

    Processes user messages through stages:
    LANGUAGE -> LOCATION -> PRIMARY_MEMBER -> OTHER_MEMBERS -> HOUSEHOLD -> COMPLETE
    """

    STAGES = list(IntakeStage)
    MAX_RETRIES = 2
    HOUSEHOLD_FIELD_ORDER = [
        "total_annual_income",
        "land_acres",
        "ration_card_type",
        "housing_type",
        "caste_category",
    ]

    def __init__(self):
        """Initialize the Intake Agent."""
        self._retry_counts: Dict[str, int] = {}

    def _detect_intent(self, message: str) -> Optional[str]:
        """
        Detect scheme category intent from user message.

        Args:
            message: User's input message

        Returns:
            Category string (housing, education, health, agriculture, pension) or None
        """
        message_lower = message.lower()
        for category, keywords in CATEGORY_KEYWORDS.items():
            if any(kw in message_lower for kw in keywords):
                return category
        return None

    def process(
        self,
        user_message: str,
        profile: Dict[str, Any],
        intake_stage: str,
        language: str = "en",
        retry_count: int = 0,
    ) -> AgentResponse:
        """
        Process user message and update profile.

        Args:
            user_message: User's input message
            profile: Current profile state
            intake_stage: Current intake sub-stage
            language: User's preferred language
            retry_count: Number of retries for current field

        Returns:
            AgentResponse with updated profile and next question
        """
        logger.info(f"Processing intake: stage={intake_stage}, lang={language}")

        try:
            # Convert string stage to enum
            current_stage = IntakeStage(intake_stage) if isinstance(intake_stage, str) else intake_stage

            if user_message and user_message.lower().strip() in {"edit last answer", "edit", "change answer"}:
                return AgentResponse.missing_info(
                    required_fields=self._required_fields_for_stage(current_stage),
                    next_question=self._question_for_stage(current_stage, language),
                    data={"profile": profile, "intake_stage": current_stage.value}
                )

            # Handle each stage
            if current_stage == IntakeStage.LANGUAGE:
                return self._handle_language_stage(user_message, profile)

            elif current_stage == IntakeStage.LOCATION:
                return self._handle_location_stage(user_message, profile, language, retry_count)

            elif current_stage == IntakeStage.PRIMARY_MEMBER:
                return self._handle_primary_member_stage(user_message, profile, language, retry_count)

            elif current_stage == IntakeStage.OTHER_MEMBERS:
                return self._handle_other_members_stage(user_message, profile, language, retry_count)

            elif current_stage == IntakeStage.HOUSEHOLD:
                return self._handle_household_stage(user_message, profile, language, retry_count)

            elif current_stage == IntakeStage.COMPLETE:
                return AgentResponse.success(
                    data={"profile": profile, "intake_stage": IntakeStage.COMPLETE.value},
                    message="Profile collection complete"
                )

            else:
                # Unknown stage, start from beginning
                return self._get_language_question()

        except Exception as e:
            logger.error(f"Intake processing error: {str(e)}")
            return AgentResponse.error(f"Error processing input: {str(e)}")

    def _required_fields_for_stage(self, stage: IntakeStage) -> List[str]:
        if stage == IntakeStage.LOCATION:
            return ["state", "district"]
        if stage == IntakeStage.PRIMARY_MEMBER:
            return ["name", "age", "gender", "occupation"]
        if stage == IntakeStage.OTHER_MEMBERS:
            return ["other_members"]
        if stage == IntakeStage.HOUSEHOLD:
            return ["total_annual_income"]
        return ["preferred_language"]

    def _question_for_stage(self, stage: IntakeStage, language: str) -> str:
        if stage == IntakeStage.LOCATION:
            return INTAKE_QUESTIONS["LOCATION"][language]
        if stage == IntakeStage.PRIMARY_MEMBER:
            return INTAKE_QUESTIONS["PRIMARY_MEMBER"][language]
        if stage == IntakeStage.OTHER_MEMBERS:
            return INTAKE_QUESTIONS["OTHER_MEMBERS_CONTINUE"][language]
        if stage == IntakeStage.HOUSEHOLD:
            return INTAKE_QUESTIONS["HOUSEHOLD_INCOME_ONLY"][language]
        return INTAKE_QUESTIONS["LANGUAGE"]["en"]

    def get_initial_question(self, language: str = "en") -> AgentResponse:
        """Get the initial question to start intake."""
        return self._get_language_question()

    def _get_language_question(self) -> AgentResponse:
        """Return the language selection question."""
        return AgentResponse.missing_info(
            required_fields=["preferred_language"],
            next_question=INTAKE_QUESTIONS["LANGUAGE"]["en"],
            data={"intake_stage": IntakeStage.LANGUAGE.value}
        )

    def _handle_language_stage(
        self,
        user_message: str,
        profile: Dict[str, Any]
    ) -> AgentResponse:
        """Handle language preference selection."""
        detected = self._detect_language(user_message)
        language = detected.get("detected_language", "en")

        # Update profile
        profile["preferred_language"] = language

        # Detect intent from first message (scheme category user is interested in)
        if not profile.get("requested_category"):
            intent = self._detect_intent(user_message)
            if intent:
                profile["requested_category"] = intent
                logger.info(f"Detected intent: {intent}")

        # Move to location stage
        return AgentResponse.missing_info(
            required_fields=["state", "district"],
            next_question=INTAKE_QUESTIONS["LOCATION"][language],
            data={
                "profile": profile,
                "intake_stage": IntakeStage.LOCATION.value,
                "extracted_data": {"preferred_language": language}
            }
        )

    def _handle_location_stage(
        self,
        user_message: str,
        profile: Dict[str, Any],
        language: str,
        retry_count: int
    ) -> AgentResponse:
        """Handle location information collection."""
        extracted = self._extract_location(user_message, profile, language)

        location = profile.get("location", {})

        # Update location from extracted data
        if extracted.get("state"):
            location["state"] = self._normalize_state(extracted["state"])
        if extracted.get("district"):
            location["district"] = extracted["district"].strip().title()
        if extracted.get("is_rural") is not None:
            location["is_rural"] = extracted["is_rural"]

        profile["location"] = location

        # Check if we have required location fields
        if location.get("state") and location.get("district"):
            # Move to primary member stage
            return AgentResponse.missing_info(
                required_fields=["name", "age", "gender", "occupation"],
                next_question=INTAKE_QUESTIONS["PRIMARY_MEMBER"][language],
                data={
                    "profile": profile,
                    "intake_stage": IntakeStage.PRIMARY_MEMBER.value,
                    "extracted_data": extracted
                }
            )
        elif location.get("state") and not location.get("district"):
            # Have state, need district
            question = INTAKE_QUESTIONS["LOCATION_STATE_ONLY"][language].format(
                state=location["state"]
            )
            return AgentResponse.missing_info(
                required_fields=["district"],
                next_question=question,
                data={
                    "profile": profile,
                    "intake_stage": IntakeStage.LOCATION.value,
                    "extracted_data": extracted
                }
            )
        else:
            # Need to retry or mark as unknown
            if retry_count >= self.MAX_RETRIES:
                # Mark as unknown and proceed
                location["state"] = location.get("state", "UNKNOWN")
                location["district"] = location.get("district", "UNKNOWN")
                profile["location"] = location
                return AgentResponse.missing_info(
                    required_fields=["name", "age", "gender", "occupation"],
                    next_question=INTAKE_QUESTIONS["PRIMARY_MEMBER"][language],
                    data={
                        "profile": profile,
                        "intake_stage": IntakeStage.PRIMARY_MEMBER.value,
                    }
                )
            else:
                # Retry with clarification
                return AgentResponse.missing_info(
                    required_fields=["state", "district"],
                    next_question=INTAKE_QUESTIONS["CLARIFICATION_GENERIC"][language] + " " + INTAKE_QUESTIONS["LOCATION"][language],
                    data={
                        "profile": profile,
                        "intake_stage": IntakeStage.LOCATION.value,
                        "retry_count": retry_count + 1
                    }
                )

    def _handle_primary_member_stage(
        self,
        user_message: str,
        profile: Dict[str, Any],
        language: str,
        retry_count: int
    ) -> AgentResponse:
        """Handle primary family member information collection."""
        extracted = self._extract_member(user_message, profile, language, is_primary=True)

        family_members = profile.get("family_members", [])

        # Check for partial_member from previous turn and merge with new extraction
        partial_member = profile.get("_partial_member")
        if partial_member:
            # Merge: new extraction takes priority, fall back to partial_member
            for key in ["name", "age", "gender", "occupation"]:
                if not extracted.get(key) and partial_member.get(key):
                    extracted[key] = partial_member[key]
            # Clear the partial member from profile
            del profile["_partial_member"]

        # Create primary member entry
        if extracted.get("name") or extracted.get("age") or extracted.get("occupation"):
            member = {
                "name": extracted.get("name", "Primary Member"),
                "age": extracted.get("age"),
                "gender": extracted.get("gender", "male"),
                "relationship": "self",
                "occupation": self._normalize_occupation(extracted.get("occupation"))
            }

            # Check what's missing
            missing = []
            if not member.get("age"):
                missing.append("age")
            if not member.get("occupation"):
                missing.append("occupation")

            if missing and retry_count < self.MAX_RETRIES:
                # Ask for missing fields
                if "age" in missing:
                    question = INTAKE_QUESTIONS["PRIMARY_MEMBER_AGE"][language]
                elif "occupation" in missing:
                    question = INTAKE_QUESTIONS["PRIMARY_MEMBER_OCCUPATION"][language]
                else:
                    question = INTAKE_QUESTIONS["PRIMARY_MEMBER"][language]

                # Store partial member in profile for next turn
                profile["_partial_member"] = member

                return AgentResponse.missing_info(
                    required_fields=missing,
                    next_question=question,
                    data={
                        "profile": profile,
                        "intake_stage": IntakeStage.PRIMARY_MEMBER.value,
                        "retry_count": retry_count + 1
                    }
                )

            # Add member (with defaults for missing fields)
            member["age"] = member.get("age") or 0
            member["occupation"] = member.get("occupation") or "unknown"

            # Update or add primary member
            primary_exists = False
            for i, m in enumerate(family_members):
                if m.get("relationship") == "self":
                    family_members[i] = member
                    primary_exists = True
                    break

            if not primary_exists:
                family_members.insert(0, member)

            profile["family_members"] = family_members

            # Move to other members stage
            return AgentResponse.missing_info(
                required_fields=["other_members"],
                next_question=INTAKE_QUESTIONS["OTHER_MEMBERS"][language],
                data={
                    "profile": profile,
                    "intake_stage": IntakeStage.OTHER_MEMBERS.value,
                    "extracted_data": extracted
                }
            )
        else:
            # Could not extract, retry
            if retry_count >= self.MAX_RETRIES:
                # Add default primary member and continue
                family_members.append({
                    "name": "Self",
                    "age": 0,
                    "gender": "unknown",
                    "relationship": "self",
                    "occupation": "unknown"
                })
                profile["family_members"] = family_members
                return AgentResponse.missing_info(
                    required_fields=["other_members"],
                    next_question=INTAKE_QUESTIONS["OTHER_MEMBERS"][language],
                    data={
                        "profile": profile,
                        "intake_stage": IntakeStage.OTHER_MEMBERS.value,
                    }
                )
            else:
                return AgentResponse.missing_info(
                    required_fields=["name", "age", "gender", "occupation"],
                    next_question=INTAKE_QUESTIONS["CLARIFICATION_GENERIC"][language] + " " + INTAKE_QUESTIONS["PRIMARY_MEMBER"][language],
                    data={
                        "profile": profile,
                        "intake_stage": IntakeStage.PRIMARY_MEMBER.value,
                        "retry_count": retry_count + 1
                    }
                )

    def _handle_other_members_stage(
        self,
        user_message: str,
        profile: Dict[str, Any],
        language: str,
        retry_count: int
    ) -> AgentResponse:
        """Handle other family members collection."""
        pending_correction = profile.get("_pending_correction")

        if pending_correction and pending_correction.get("type") == "relationship":
            suggestion = pending_correction.get("value")
            followup_idx = pending_correction.get("member_index")
            members = profile.get("family_members", [])
            member_name = f"Member {followup_idx + 1}" if followup_idx is not None else "Member"
            if isinstance(followup_idx, int) and 0 <= followup_idx < len(members):
                member_name = members[followup_idx].get("name", member_name)

            if self._is_yes(user_message):
                if isinstance(followup_idx, int) and 0 <= followup_idx < len(members):
                    members[followup_idx]["relationship"] = suggestion
                    members[followup_idx]["gender"] = self._infer_gender_from_relationship(suggestion)
                profile.pop("_pending_correction", None)
                profile.pop("_followup_member_index", None)

                followup_result = self._check_members_need_followup(profile, language)
                if followup_result.get("status") == "need_followup":
                    profile["_followup_member_index"] = followup_result.get("followup_member_index")
                    return AgentResponse.missing_info(
                        required_fields=["member_details"],
                        next_question=followup_result["next_question"],
                        data={"profile": profile, "intake_stage": IntakeStage.OTHER_MEMBERS.value}
                    )
                return AgentResponse.missing_info(
                    required_fields=["other_members"],
                    next_question=INTAKE_QUESTIONS["OTHER_MEMBERS_CONTINUE"][language],
                    data={"profile": profile, "intake_stage": IntakeStage.OTHER_MEMBERS.value}
                )

            if self._is_no(user_message):
                profile.pop("_pending_correction", None)
                return AgentResponse.missing_info(
                    required_fields=["member_details"],
                    next_question=(
                        f"Please reply with one of: wife, husband, son, daughter, mother, father "
                        f"(for {member_name})."
                    ) if language == "en" else INTAKE_QUESTIONS["CLARIFICATION_GENERIC"][language],
                    data={"profile": profile, "intake_stage": IntakeStage.OTHER_MEMBERS.value}
                )

            return AgentResponse.missing_info(
                required_fields=["correction_confirm"],
                next_question=INTAKE_QUESTIONS["CORRECTION_CONFIRM_RELATIONSHIP"][language].format(
                    suggestion=suggestion,
                    name=member_name
                ),
                data={"profile": profile, "intake_stage": IntakeStage.OTHER_MEMBERS.value}
            )

        # Handle followup response for member relationship/gender
        followup_idx = profile.get('_followup_member_index')
        if followup_idx is not None:
            relationship = self._extract_relationship_from_text(user_message)
            if relationship:
                members = profile.get('family_members', [])
                if 0 <= followup_idx < len(members):
                    members[followup_idx]['relationship'] = relationship
                    members[followup_idx]['gender'] = self._infer_gender_from_relationship(relationship)
                # Remove the followup index
                del profile['_followup_member_index']
                # Check for more incomplete members
                followup_result = self._check_members_need_followup(profile, language)
                if followup_result.get("status") == "need_followup":
                    profile['_followup_member_index'] = followup_result.get("followup_member_index")
                    return AgentResponse.missing_info(
                        required_fields=["member_details"],
                        next_question=followup_result["next_question"],
                        data={
                            "profile": profile,
                            "intake_stage": IntakeStage.OTHER_MEMBERS.value,
                        }
                    )
                # All member details complete, ask if there are more members
                return AgentResponse.missing_info(
                    required_fields=["other_members"],
                    next_question=INTAKE_QUESTIONS["OTHER_MEMBERS_CONTINUE"][language],
                    data={
                        "profile": profile,
                        "intake_stage": IntakeStage.OTHER_MEMBERS.value,
                    }
                )
            suggestion = self._suggest_relationship(user_message)
            if suggestion:
                profile["_pending_correction"] = {
                    "type": "relationship",
                    "value": suggestion,
                    "member_index": followup_idx
                }
                members = profile.get("family_members", [])
                member_name = f"Member {followup_idx + 1}"
                if 0 <= followup_idx < len(members):
                    member_name = members[followup_idx].get("name", member_name)
                return AgentResponse.missing_info(
                    required_fields=["correction_confirm"],
                    next_question=INTAKE_QUESTIONS["CORRECTION_CONFIRM_RELATIONSHIP"][language].format(
                        suggestion=suggestion,
                        name=member_name
                    ),
                    data={
                        "profile": profile,
                        "intake_stage": IntakeStage.OTHER_MEMBERS.value,
                    }
                )
            # Invalid relationship reply: re-ask for the same member instead of creating a new member
            members = profile.get('family_members', [])
            member_name = f"Member {followup_idx + 1}"
            if 0 <= followup_idx < len(members):
                member_name = members[followup_idx].get("name", member_name)
            return AgentResponse.missing_info(
                required_fields=["member_details"],
                next_question=(
                    f"Please reply with one of: wife, husband, son, daughter, mother, father "
                    f"(for {member_name})."
                ) if language == "en" else INTAKE_QUESTIONS["CLARIFICATION_GENERIC"][language],
                data={
                    "profile": profile,
                    "intake_stage": IntakeStage.OTHER_MEMBERS.value,
                }
            )

        # Check if user indicates no more members
        if self._indicates_no_more(user_message):
            # Check if any members need follow-up before moving to household
            followup_result = self._check_members_need_followup(profile, language)
            if followup_result.get("status") == "need_followup":
                profile['_followup_member_index'] = followup_result.get("followup_member_index")
                return AgentResponse.missing_info(
                    required_fields=["member_details"],
                    next_question=followup_result["next_question"],
                    data={
                        "profile": profile,
                        "intake_stage": IntakeStage.OTHER_MEMBERS.value,
                    }
                )
            # Move to household stage
            return AgentResponse.missing_info(
                required_fields=["total_annual_income"],
                next_question=INTAKE_QUESTIONS["HOUSEHOLD_INCOME_ONLY"][language],
                data={
                    "profile": profile,
                    "intake_stage": IntakeStage.HOUSEHOLD.value,
                }
            )

        # Check if input has multiple lines (user entered multiple family members)
        lines = user_message.strip().split('\n')
        if len(lines) > 1:
            # Process each line as a separate family member
            family_members = profile.get("family_members", [])
            members_added = 0

            for line in lines:
                line = line.strip()
                if line:
                    member_data = self._extract_member(line, profile, language, is_primary=False)
                    if member_data.get("name") or member_data.get("age") or member_data.get("relationship"):
                        member = {
                            "name": member_data.get("name", f"Member {len(family_members) + 1}"),
                            "age": member_data.get("age", 0),
                            "gender": member_data.get("gender", "unknown"),
                            "relationship": member_data.get("relationship", "other"),
                            "occupation": self._normalize_occupation(member_data.get("occupation"))
                        }
                        family_members.append(member)
                        members_added += 1

            profile["family_members"] = family_members

            if members_added > 0:
                # Check if any members need follow-up for missing info
                followup_result = self._check_members_need_followup(profile, language)
                if followup_result.get("status") == "need_followup":
                    profile['_followup_member_index'] = followup_result.get("followup_member_index")
                    return AgentResponse.missing_info(
                        required_fields=["member_details"],
                        next_question=followup_result["next_question"],
                        data={
                            "profile": profile,
                            "intake_stage": IntakeStage.OTHER_MEMBERS.value,
                        }
                    )

                # Ask for more members or move on
                return AgentResponse.missing_info(
                    required_fields=["other_members"],
                    next_question=INTAKE_QUESTIONS["OTHER_MEMBERS_CONTINUE"][language],
                    data={
                        "profile": profile,
                        "intake_stage": IntakeStage.OTHER_MEMBERS.value,
                        "extracted_data": {"members_added": members_added}
                    }
                )

        # Try to extract member information (single line)
        extracted = self._extract_member(user_message, profile, language, is_primary=False)

        if extracted.get("name") or extracted.get("age") or extracted.get("relationship"):
            family_members = profile.get("family_members", [])

            member = {
                "name": extracted.get("name", f"Member {len(family_members) + 1}"),
                "age": extracted.get("age", 0),
                "gender": extracted.get("gender", "unknown"),
                "relationship": extracted.get("relationship", "other"),
                "occupation": self._normalize_occupation(extracted.get("occupation"))
            }

            family_members.append(member)
            profile["family_members"] = family_members

            # Ask for more members
            return AgentResponse.missing_info(
                required_fields=["other_members"],
                next_question=INTAKE_QUESTIONS["OTHER_MEMBERS_CONTINUE"][language],
                data={
                    "profile": profile,
                    "intake_stage": IntakeStage.OTHER_MEMBERS.value,
                    "extracted_data": extracted
                }
            )
        else:
            # Could not extract, assume no more members
            return AgentResponse.missing_info(
                required_fields=["total_annual_income"],
                next_question=INTAKE_QUESTIONS["HOUSEHOLD_INCOME_ONLY"][language],
                data={
                    "profile": profile,
                    "intake_stage": IntakeStage.HOUSEHOLD.value,
                }
            )

    def _handle_household_stage(
        self,
        user_message: str,
        profile: Dict[str, Any],
        language: str,
        retry_count: int
    ) -> AgentResponse:
        """Handle household information collection."""
        extracted = self._extract_household(user_message, profile, language)

        household = profile.get("household", {})

        # Update household from extracted data
        if extracted.get("total_annual_income") is not None:
            household["total_annual_income"] = extracted["total_annual_income"]
        if extracted.get("land_acres") is not None:
            household["land_acres"] = extracted["land_acres"]
        if extracted.get("housing_type"):
            household["housing_type"] = extracted["housing_type"]
        if extracted.get("caste_category"):
            household["caste_category"] = extracted["caste_category"]
        if extracted.get("ration_card_type"):
            household["ration_card_type"] = self._normalize_ration_card(extracted["ration_card_type"])

        # Keep canonical nested structure expected by some scheme rules
        assets = household.get("assets", {})
        if household.get("land_acres") is not None:
            assets["land_acres"] = household["land_acres"]
        if household.get("housing_type"):
            assets["housing_type"] = household["housing_type"]
        if assets:
            household["assets"] = assets

        profile["household"] = household

        # One-by-one intake: determine next missing household field.
        missing_fields = self._missing_household_fields(household)

        if not missing_fields:
            return AgentResponse.success(
                data={
                    "profile": profile,
                    "intake_stage": IntakeStage.COMPLETE.value,
                    "extracted_data": extracted
                },
                message="Profile collection complete"
            )

        current_field = missing_fields[0]
        if self._indicates_skip(user_message) and current_field in {"housing_type", "caste_category"}:
            household[current_field] = "UNKNOWN"
            profile["household"] = household
            missing_fields = self._missing_household_fields(household)
            if not missing_fields:
                return AgentResponse.success(
                    data={"profile": profile, "intake_stage": IntakeStage.COMPLETE.value},
                    message="Profile collection complete"
                )
            current_field = missing_fields[0]

        if current_field == "total_annual_income" and retry_count >= self.MAX_RETRIES:
            household["total_annual_income"] = 0
            profile["household"] = household
            missing_fields = self._missing_household_fields(household)
            if not missing_fields:
                return AgentResponse.success(
                    data={"profile": profile, "intake_stage": IntakeStage.COMPLETE.value},
                    message="Profile collection complete (income unknown)"
                )
            current_field = missing_fields[0]

        return AgentResponse.missing_info(
            required_fields=[current_field],
            next_question=self._household_question_for_field(current_field, language),
            data={
                "profile": profile,
                "intake_stage": IntakeStage.HOUSEHOLD.value,
                "retry_count": retry_count + (1 if extracted.get(current_field) is None else 0)
            }
        )

    # -------------------------
    # Extraction Helper Methods
    # -------------------------

    def _detect_language(self, user_message: str) -> Dict[str, Any]:
        """Detect language from user response."""
        message_lower = user_message.lower().strip()

        # Check for explicit mentions
        if any(w in message_lower for w in ["hindi", "हिंदी", "हिन्दी"]):
            return {"detected_language": "hi", "confidence": 1.0, "user_explicit_choice": True}
        if any(w in message_lower for w in ["marathi", "मराठी"]):
            return {"detected_language": "mr", "confidence": 1.0, "user_explicit_choice": True}
        if any(w in message_lower for w in ["english", "अंग्रेजी", "इंग्लिश"]):
            return {"detected_language": "en", "confidence": 1.0, "user_explicit_choice": True}

        # Check script (Devanagari = Hindi/Marathi)
        if re.search(r'[\u0900-\u097F]', user_message):
            # Has Devanagari characters - could be Hindi or Marathi
            # Default to Hindi for Devanagari
            return {"detected_language": "hi", "confidence": 0.7, "user_explicit_choice": False}

        # Default to English
        return {"detected_language": "en", "confidence": 0.5, "user_explicit_choice": False}

    def _extract_location(
        self,
        user_message: str,
        profile: Dict[str, Any],
        language: str
    ) -> Dict[str, Any]:
        """Extract location information from user message."""
        extracted = {}
        message_lower = user_message.lower()
        location = profile.get("location", {})

        # Try to extract state
        for key, value in STATE_MAPPING.items():
            if key in message_lower:
                extracted["state"] = value
                break

        # Extract district from comma-separated location like "Rajasthan, Kekri, Rural"
        parts = [p.strip() for p in re.split(r"[,\n]", user_message) if p.strip()]
        if len(parts) >= 2:
            first_part = parts[0].lower().strip(" .")
            if first_part in STATE_MAPPING and not extracted.get("district"):
                extracted["district"] = parts[1].strip(" .")

        # Extract district (heuristic: word after state token)
        words = user_message.split()
        for i, word in enumerate(words):
            cleaned_word = word.lower().strip(",. ")
            # Skip if it's a state name
            if cleaned_word in STATE_MAPPING:
                # Next word might be district
                if i + 1 < len(words):
                    extracted["district"] = words[i + 1].strip(",. ")
                continue

        # Check for rural/urban
        if any(w in message_lower for w in ["rural", "village", "gaon", "gramin", "gaav"]):
            extracted["is_rural"] = True
        elif any(w in message_lower for w in ["urban", "city", "shehar", "shahari", "shahri"]):
            extracted["is_rural"] = False

        # If state is already known and user replies with district only (e.g., "kekri")
        district_missing = not location.get("district")
        has_known_state = bool(location.get("state") or extracted.get("state"))
        if district_missing and has_known_state and not extracted.get("district"):
            cleaned_msg = re.sub(r"\s+", " ", re.sub(r"[^a-zA-Z\s-]", " ", user_message)).strip()
            generic_tokens = {
                "rural", "urban", "village", "city", "gaon", "gramin", "gaav",
                "yes", "no", "ok", "n", "y", "ha", "haan", "nahi"
            }
            tokens = [t for t in cleaned_msg.lower().split() if t]
            if tokens and not any(t in generic_tokens for t in tokens):
                extracted["district"] = cleaned_msg

        # If either field is still missing after combining with existing profile, use LLM fallback
        effective_state = extracted.get("state") or location.get("state")
        effective_district = extracted.get("district") or location.get("district")
        if not effective_state or not effective_district:
            try:
                llm_result = invoke_with_json_output(
                    prompt=INTAKE_EXTRACTION_PROMPT.format(
                        field_type="location (state, district, rural/urban)",
                        user_input=user_message,
                        language=language,
                        current_profile=json.dumps(profile),
                        intake_stage="LOCATION"
                    ),
                    temperature=0.2
                )
                if llm_result.get("extracted"):
                    extracted.update(llm_result["extracted"])
            except Exception as e:
                logger.warning(f"LLM extraction failed: {e}")

        return extracted

    def _extract_member(
        self,
        user_message: str,
        profile: Dict[str, Any],
        language: str,
        is_primary: bool = False
    ) -> Dict[str, Any]:
        """Extract family member information from user message."""
        extracted = {}

        # Extract age (numbers in range 0-120)
        age_match = re.search(r'\b(\d{1,3})\b', user_message)
        if age_match:
            age = int(age_match.group(1))
            if 0 <= age <= 120:
                extracted["age"] = age

        # Extract gender
        message_lower = user_message.lower()
        if any(w in message_lower for w in ["male", "man", "purush", "aadmi", "ladka", "boy"]):
            extracted["gender"] = "male"
        elif any(w in message_lower for w in ["female", "woman", "mahila", "aurat", "ladki", "girl", "stri"]):
            extracted["gender"] = "female"

        # Extract occupation
        for key, value in OCCUPATION_MAPPING.items():
            if key in message_lower:
                extracted["occupation"] = value
                break

        # Extract relationship (for non-primary members)
        if not is_primary:
            if any(w in message_lower for w in ["wife", "patni", "biwi"]):
                extracted["relationship"] = "spouse"
                extracted["gender"] = "female"
            elif any(w in message_lower for w in ["husband", "pati"]):
                extracted["relationship"] = "spouse"
                extracted["gender"] = "male"
            elif any(w in message_lower for w in ["son", "beta", "ladka"]):
                extracted["relationship"] = "child"
                extracted["gender"] = "male"
            elif any(w in message_lower for w in ["daughter", "beti", "ladki"]):
                extracted["relationship"] = "child"
                extracted["gender"] = "female"
            elif any(w in message_lower for w in ["father", "papa", "pita", "baap"]):
                extracted["relationship"] = "parent"
                extracted["gender"] = "male"
            elif any(w in message_lower for w in ["mother", "maa", "mata", "amma"]):
                extracted["relationship"] = "parent"
                extracted["gender"] = "female"
            elif any(w in message_lower for w in ["brother", "bhai"]):
                extracted["relationship"] = "sibling"
                extracted["gender"] = "male"
            elif any(w in message_lower for w in ["sister", "behen", "didi"]):
                extracted["relationship"] = "sibling"
                extracted["gender"] = "female"

        # Try to extract name (first word that looks like a name)
        # Exclude common words that are often confused with names
        EXCLUDED_NAMES = {"no", "yes", "ok", "done", "next", "skip", "none", "nahi", "bas", "haan", "ji",
                          "hi", "hello", "main", "mera", "meri", "naam", "name", "hai", "hoon", "hu"}
        # Also exclude relationship keywords
        RELATIONSHIP_KEYWORDS = {"wife", "husband", "son", "daughter", "mother", "father", "sister", "brother",
                                 "patni", "pati", "beta", "beti", "maa", "mata", "papa", "pita", "bhai", "behen",
                                 "ladka", "ladki", "baccha", "bachcha", "child"}

        words = user_message.split()

        # First, try the first word as name (handles lowercase names like "sunita 52")
        if words and not extracted.get("name"):
            first_word = words[0].strip(",.")
            first_word_lower = first_word.lower()
            if (first_word and
                len(first_word) > 1 and
                not first_word.isdigit() and
                first_word_lower not in EXCLUDED_NAMES and
                first_word_lower not in OCCUPATION_MAPPING and
                first_word_lower not in STATE_MAPPING and
                first_word_lower not in RELATIONSHIP_KEYWORDS):
                extracted["name"] = first_word.capitalize()

        # Fallback: check for any capitalized word in the message
        if not extracted.get("name"):
            for word in words:
                clean_word = word.strip(",.")
                if clean_word and clean_word[0].isupper() and len(clean_word) > 1:
                    if (clean_word.lower() not in OCCUPATION_MAPPING and
                        clean_word.lower() not in STATE_MAPPING and
                        clean_word.lower() not in EXCLUDED_NAMES and
                        clean_word.lower() not in RELATIONSHIP_KEYWORDS):
                        extracted["name"] = clean_word
                        break

        # If we couldn't extract much, use LLM
        if not extracted.get("age") and not extracted.get("occupation"):
            try:
                field_type = "primary family member (name, age, gender, occupation)" if is_primary else "family member (name, age, relationship, occupation)"
                llm_result = invoke_with_json_output(
                    prompt=INTAKE_EXTRACTION_PROMPT.format(
                        field_type=field_type,
                        user_input=user_message,
                        language=language,
                        current_profile=json.dumps(profile),
                        intake_stage="PRIMARY_MEMBER" if is_primary else "OTHER_MEMBERS"
                    ),
                    temperature=0.2
                )
                if llm_result.get("extracted"):
                    extracted.update(llm_result["extracted"])
            except Exception as e:
                logger.warning(f"LLM extraction failed: {e}")

        return extracted

    def _extract_household(
        self,
        user_message: str,
        profile: Dict[str, Any],
        language: str
    ) -> Dict[str, Any]:
        """Extract household information from user message."""
        extracted = {}
        message_lower = user_message.lower()

        # Extract income (look for numbers)
        income = self._extract_amount(user_message)
        if income is not None:
            extracted["total_annual_income"] = income

        # Extract land acres
        land_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:acre|acres|एकड़|एकर)', message_lower)
        if land_match:
            extracted["land_acres"] = float(land_match.group(1))

        # Extract land in hectares and convert to acres
        hectare_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:hectare|hectares|ha)\b', message_lower)
        if hectare_match:
            hectares = float(hectare_match.group(1))
            extracted["land_acres"] = round(hectares * 2.47105, 2)

        # Check for no land
        if any(w in message_lower for w in ["no land", "nahi", "nahiye", "0 acre", "zero"]):
            extracted["land_acres"] = 0

        # Extract ration card type
        for key, value in RATION_CARD_MAPPING.items():
            if key in message_lower:
                extracted["ration_card_type"] = value
                break

        # Extract housing type
        for key, value in HOUSING_TYPE_MAPPING.items():
            if key in message_lower:
                extracted["housing_type"] = value
                break

        # Extract caste category
        for key, value in CASTE_CATEGORY_MAPPING.items():
            if re.search(rf"\b{re.escape(key)}\b", message_lower):
                extracted["caste_category"] = value
                break

        # If we couldn't extract income, use LLM
        if extracted.get("total_annual_income") is None:
            try:
                llm_result = invoke_with_json_output(
                    prompt=INTAKE_EXTRACTION_PROMPT.format(
                        field_type="household information (annual income, land in acres/hectares, ration card type, housing type, caste category)",
                        user_input=user_message,
                        language=language,
                        current_profile=json.dumps(profile),
                        intake_stage="HOUSEHOLD"
                    ),
                    temperature=0.2
                )
                if llm_result.get("extracted"):
                    extracted.update(llm_result["extracted"])
            except Exception as e:
                logger.warning(f"LLM extraction failed: {e}")

        return extracted

    def _extract_amount(self, text: str) -> Optional[int]:
        """Extract monetary amount from text, handling Indian number words."""
        text_lower = text.lower()

        # Look for patterns like "80000", "80,000", "80k", "80 thousand"
        # Pattern 1: Plain numbers
        match = re.search(r'(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+)', text)
        if match:
            num_str = match.group(1).replace(",", "")
            try:
                num = float(num_str)

                # Check for multipliers after the number
                rest_of_text = text_lower[match.end():]
                if any(w in rest_of_text[:15] for w in ["lakh", "lac"]):
                    return int(num * 100000)
                elif any(w in rest_of_text[:15] for w in ["thousand", "hazaar", "hazar", "k"]):
                    return int(num * 1000)
                elif any(w in rest_of_text[:15] for w in ["crore", "cr"]):
                    return int(num * 10000000)
                else:
                    # If small number without multiplier, might be in lakhs if context suggests
                    if num < 10:
                        return int(num * 100000)  # Assume lakhs
                    elif num < 1000:
                        return int(num * 1000)  # Assume thousands
                    else:
                        return int(num)
            except ValueError:
                pass

        # Check for number words
        for word, value in NUMBER_WORDS.items():
            if word in text_lower:
                # This is a simplified approach - would need more logic for complex expressions
                return value

        return None

    def _indicates_no_more(self, text: str) -> bool:
        """Check if user indicates no more family members."""
        text_lower = text.lower()
        no_more_phrases = [
            "no more", "no one", "nobody", "none",
            "that's all", "thats all", "that is all", "all done",
            "bas", "bas itne", "bas itna", "itne hi",
            "nahi", "nahi hai", "aur koi nahi",
            "bas evdhe", "nahiye", "aankhi kon nahi"
        ]
        return any(phrase in text_lower for phrase in no_more_phrases)

    def _check_members_need_followup(self, profile: Dict[str, Any], language: str) -> Dict[str, Any]:
        """Check if any family members need follow-up for missing info."""
        family = profile.get("family_members", [])
        incomplete = []

        for i, m in enumerate(family):
            # Skip primary member (relationship == "self")
            if m.get("relationship") == "self":
                continue
            # Check for incomplete info
            if m.get("relationship") == "other" or m.get("gender") == "unknown":
                incomplete.append((i, m.get("name", f"Member {i+1}")))

        if incomplete:
            idx, name = incomplete[0]
            # Generate question based on language
            if language == "hi":
                question = f"{name} के लिए, कृपया बताएं: यह व्यक्ति आपकी/आपके पत्नी/पति/बेटा/बेटी/माता/पिता में से कौन है?"
            elif language == "mr":
                question = f"{name} साठी, कृपया सांगा: ही व्यक्ती तुमची पत्नी/पती/मुलगा/मुलगी/आई/वडील कोण आहे?"
            else:
                question = f"For {name}, please specify: Is this person your wife/husband/son/daughter/mother/father?"
            return {
                "status": "need_followup",
                "next_question": question,
                "followup_member_index": idx
            }

        return {"status": "complete"}

    def _missing_household_fields(self, household: Dict[str, Any]) -> List[str]:
        """Return household fields still missing in intended capture order."""
        missing: List[str] = []
        for field in self.HOUSEHOLD_FIELD_ORDER:
            value = household.get(field)
            if value is None or value == "":
                missing.append(field)
        return missing

    def _household_question_for_field(self, field: str, language: str) -> str:
        """Get one-by-one household question for a specific field."""
        mapping = {
            "total_annual_income": "HOUSEHOLD_INCOME_ONLY",
            "land_acres": "HOUSEHOLD_LAND_ONLY",
            "ration_card_type": "HOUSEHOLD_RATION_ONLY",
            "housing_type": "HOUSEHOLD_HOUSING_ONLY",
            "caste_category": "HOUSEHOLD_CASTE_ONLY",
        }
        key = mapping.get(field, "HOUSEHOLD_INCOME_ONLY")
        return INTAKE_QUESTIONS[key][language]

    def _normalize_state(self, state: str) -> str:
        """Normalize state name to standard format."""
        if not state:
            return state
        state_lower = state.lower().strip()
        return STATE_MAPPING.get(state_lower, state.title())

    def _normalize_occupation(self, occupation: Optional[str]) -> Optional[str]:
        """Normalize occupation to standard format."""
        if not occupation:
            return None
        occ_lower = occupation.lower().strip()
        return OCCUPATION_MAPPING.get(occ_lower, occupation.lower())

    def _normalize_ration_card(self, ration_type: str) -> str:
        """Normalize ration card type."""
        if not ration_type:
            return "None"
        type_lower = ration_type.lower().strip()
        return RATION_CARD_MAPPING.get(type_lower, ration_type.upper())

    def _extract_relationship_from_text(self, text: str) -> Optional[str]:
        """Extract relationship keyword from user response."""
        text_lower = text.lower().strip()
        for rel in RELATIONSHIP_MAP:
            if rel in text_lower:
                return rel
        return None

    def _suggest_relationship(self, text: str) -> Optional[str]:
        """Suggest closest relationship keyword for misspelled user input."""
        tokens = re.findall(r"[a-zA-Z]+", text.lower())
        if not tokens:
            return None
        for token in tokens:
            matches = get_close_matches(token, RELATIONSHIP_MAP.keys(), n=1, cutoff=0.75)
            if matches:
                return matches[0]
        return None

    def _is_yes(self, text: str) -> bool:
        text_lower = text.lower().strip()
        return text_lower in {"y", "yes", "haan", "ha", "ho", "ok", "correct", "right"}

    def _is_no(self, text: str) -> bool:
        text_lower = text.lower().strip()
        return text_lower in {"n", "no", "nahin", "nahi", "nope", "wrong"}

    def _indicates_skip(self, text: str) -> bool:
        text_lower = text.lower().strip()
        return text_lower in {"skip", "na", "n/a", "not sure", "don't know", "dont know"}

    def _infer_gender_from_relationship(self, relationship: str) -> str:
        """Infer gender from relationship keyword."""
        return RELATIONSHIP_MAP.get(relationship, (None, 'unknown'))[1]
