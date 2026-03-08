"""
Stacking Agent - Deterministic conflict resolution and stack detection.

Resolves scheme conflicts at per-member level and detects beneficial scheme stacks.
NO LLM - pure deterministic logic.
"""

import json
import logging
import os
from collections import defaultdict
from typing import Any, Dict, List, Optional, Set, Tuple

from agents.contracts import AgentResponse, AgentStatus

logger = logging.getLogger(__name__)

# Frequency multipliers for annual benefit calculation
FREQUENCY_MULTIPLIERS = {
    "monthly": 12,
    "quarterly": 4,
    "yearly": 1,
    "annual": 1,
    "one-time": 1,
    "one_time": 1,
    "lump_sum": 1,
}


class StackingAgent:
    """
    Deterministic agent for scheme conflict resolution and stack detection.

    Responsibilities:
    1. Build conflict graph from stacking_map.json + scheme conflicts_with fields
    2. Resolve per-member conflicts (highest eligibility_score wins)
    3. Calculate total annual benefit
    4. Detect matching stacks with progress tracking
    """

    def __init__(self, stacking_map_path: str = None, document_registry_path: str = None):
        """
        Initialize StackingAgent.

        Args:
            stacking_map_path: Path to stacking_map.json. If None, uses default.
            document_registry_path: Path to document_registry.json. If None, uses default.
        """
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

        if stacking_map_path is None:
            stacking_map_path = os.path.join(base_dir, "data", "stacking_map.json")
        if document_registry_path is None:
            document_registry_path = os.path.join(base_dir, "data", "document_registry.json")

        self.stacking_map_path = stacking_map_path
        self.stacking_map = self._load_stacking_map()
        self.document_registry = self._load_document_registry(document_registry_path)

        # Will be set during process() for use by helper methods
        self.eligible_schemes: List[Dict[str, Any]] = []

    def _load_stacking_map(self) -> Dict[str, Any]:
        """Load stacking_map.json with fallback to empty defaults."""
        try:
            if os.path.exists(self.stacking_map_path):
                with open(self.stacking_map_path, "r") as f:
                    return json.load(f)
            else:
                logger.warning(f"Stacking map not found at {self.stacking_map_path}")
                return {"stacks": [], "conflicts": [], "document_unlocks": []}
        except Exception as e:
            logger.error(f"Failed to load stacking map: {e}")
            return {"stacks": [], "conflicts": [], "document_unlocks": []}

    def _load_document_registry(self, path: str) -> Dict[str, Any]:
        """Load document_registry.json with fallback to empty defaults."""
        try:
            if os.path.exists(path):
                with open(path, "r") as f:
                    return json.load(f)
            else:
                logger.warning(f"Document registry not found at {path}")
                return {"documents": []}
        except Exception as e:
            logger.error(f"Failed to load document registry: {e}")
            return {"documents": []}

    def _resolve_scheme_names(self, scheme_ids: List[str]) -> List[str]:
        """Resolve scheme IDs to display names."""
        names = []
        for sid in scheme_ids:
            # Look up in eligible_schemes if available
            scheme = next((s for s in self.eligible_schemes if s.get("scheme_id") == sid), None)
            if scheme:
                names.append(scheme.get("scheme_name", scheme.get("name", sid)))
            else:
                names.append(sid)  # Fallback to ID
        return names

    def _resolve_doc_names(self, doc_types: List[str]) -> List[str]:
        """Resolve doc_types to display names."""
        names = []
        for doc in doc_types:
            doc_info = next(
                (d for d in self.document_registry.get("documents", []) if d.get("doc_type") == doc),
                None
            )
            if doc_info:
                names.append(doc_info.get("name", doc))
            else:
                # Fallback: convert snake_case to Title Case
                names.append(doc.replace("_", " ").title())
        return names

    def _build_conflict_graph(self) -> Dict[str, Set[str]]:
        """
        Build bidirectional conflict graph from stacking_map conflicts.

        Returns:
            Dict mapping scheme_id to set of conflicting scheme_ids
        """
        conflict_graph: Dict[str, Set[str]] = defaultdict(set)

        for conflict in self.stacking_map.get("conflicts", []):
            scheme_a = conflict.get("scheme_a", "")
            scheme_b = conflict.get("scheme_b", "")
            reason = conflict.get("reason", "")

            if scheme_a and scheme_b:
                conflict_graph[scheme_a].add(scheme_b)
                conflict_graph[scheme_b].add(scheme_a)
                logger.debug(f"Conflict: {scheme_a} <-> {scheme_b}: {reason}")

        return conflict_graph

    def _merge_scheme_conflicts(
        self,
        eligible_schemes: List[Dict[str, Any]],
        conflict_graph: Dict[str, Set[str]]
    ) -> Dict[str, Set[str]]:
        """
        Merge scheme.conflicts_with fields into the conflict graph.

        Args:
            eligible_schemes: List of eligible scheme dicts
            conflict_graph: Existing conflict graph from stacking_map

        Returns:
            Updated conflict graph
        """
        for scheme in eligible_schemes:
            scheme_id = scheme.get("scheme_id", "")
            conflicts_with = scheme.get("conflicts_with", [])

            for conflicting_id in conflicts_with:
                if conflicting_id:
                    conflict_graph[scheme_id].add(conflicting_id)
                    conflict_graph[conflicting_id].add(scheme_id)

        return conflict_graph

    def _get_qualifying_members(self, scheme: Dict[str, Any]) -> Set[str]:
        """
        Get set of qualifying member IDs for a scheme.

        Falls back to household-level if no qualifying_members specified.
        """
        members = scheme.get("qualifying_members", [])
        if not members:
            # Treat as household-level
            return {"__household__"}
        return set(members)

    def _resolve_conflicts(
        self,
        eligible_schemes: List[Dict[str, Any]],
        conflict_graph: Dict[str, Set[str]]
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Resolve conflicts at per-member level.

        For each conflict pair:
        - If SAME member qualifies for both: keep higher eligibility_score
        - If DIFFERENT members: keep both schemes

        Args:
            eligible_schemes: List of eligible scheme dicts
            conflict_graph: Bidirectional conflict graph

        Returns:
            Tuple of (final_schemes, conflicts_resolved)
        """
        # Build scheme lookup
        scheme_map = {s.get("scheme_id"): s for s in eligible_schemes}
        scheme_ids = set(scheme_map.keys())

        # Track removed schemes and why
        removed_schemes: Dict[str, Dict[str, Any]] = {}  # scheme_id -> resolution info

        # Check each pair of schemes for conflicts
        processed_pairs: Set[Tuple[str, str]] = set()

        for scheme_id_a in scheme_ids:
            conflicts = conflict_graph.get(scheme_id_a, set())

            for scheme_id_b in conflicts:
                # Skip if already processed or B not in eligible schemes
                if scheme_id_b not in scheme_ids:
                    continue

                pair = tuple(sorted([scheme_id_a, scheme_id_b]))
                if pair in processed_pairs:
                    continue
                processed_pairs.add(pair)

                # Skip if either scheme already removed
                if scheme_id_a in removed_schemes or scheme_id_b in removed_schemes:
                    continue

                scheme_a = scheme_map[scheme_id_a]
                scheme_b = scheme_map[scheme_id_b]

                # Check if same member qualifies for both
                members_a = self._get_qualifying_members(scheme_a)
                members_b = self._get_qualifying_members(scheme_b)

                # Find overlapping members
                overlapping_members = members_a & members_b

                if overlapping_members:
                    # SAME member conflict - resolve by eligibility score
                    score_a = scheme_a.get("eligibility_score", 0)
                    score_b = scheme_b.get("eligibility_score", 0)

                    # Determine winner (higher score wins, A wins ties)
                    if score_a >= score_b:
                        winner, loser = scheme_a, scheme_b
                    else:
                        winner, loser = scheme_b, scheme_a

                    # Get conflict reason from stacking_map
                    reason = self._get_conflict_reason(winner["scheme_id"], loser["scheme_id"])

                    # Record the resolution for each overlapping member
                    for member_id in overlapping_members:
                        removed_schemes[loser["scheme_id"]] = {
                            "removed_scheme_id": loser["scheme_id"],
                            "removed_scheme_name": loser.get("scheme_name", loser["scheme_id"]),
                            "kept_scheme_id": winner["scheme_id"],
                            "kept_scheme_name": winner.get("scheme_name", winner["scheme_id"]),
                            "reason": reason or f"Conflict resolved by eligibility score ({winner.get('eligibility_score', 0):.2f} > {loser.get('eligibility_score', 0):.2f})",
                            "member_id": member_id if member_id != "__household__" else "household",
                            "alternative_available": True
                        }

                    logger.info(
                        f"Conflict resolved: Kept {winner['scheme_id']} "
                        f"(score {score_a:.2f}) over {loser['scheme_id']} "
                        f"(score {score_b:.2f}) for member(s) {overlapping_members}"
                    )
                else:
                    # DIFFERENT members - no conflict, keep both
                    logger.debug(
                        f"No member overlap for {scheme_id_a} and {scheme_id_b}, "
                        f"keeping both"
                    )

        # Build final schemes list (excluding removed ones)
        final_schemes = [
            s for s in eligible_schemes
            if s.get("scheme_id") not in removed_schemes
        ]

        # Build conflicts_resolved list
        conflicts_resolved = list(removed_schemes.values())

        return final_schemes, conflicts_resolved

    def _get_conflict_reason(self, scheme_a: str, scheme_b: str) -> Optional[str]:
        """Get conflict reason from stacking_map."""
        for conflict in self.stacking_map.get("conflicts", []):
            if (conflict.get("scheme_a") == scheme_a and conflict.get("scheme_b") == scheme_b) or \
               (conflict.get("scheme_a") == scheme_b and conflict.get("scheme_b") == scheme_a):
                return conflict.get("reason")
        return None

    def _calculate_total_annual_benefit(self, final_schemes: List[Dict[str, Any]]) -> int:
        """
        Calculate total annual benefit from all schemes.

        Frequency conversion:
        - monthly * 12
        - quarterly * 4
        - yearly/annual * 1
        - one-time/lump_sum * 1

        Returns:
            Total annual benefit in rupees
        """
        total = 0

        for scheme in final_schemes:
            raw_amount = scheme.get("benefit_amount", 0)
            try:
                amount = float(raw_amount) if raw_amount is not None else 0.0
            except (TypeError, ValueError):
                amount = 0.0
            frequency = scheme.get("benefit_frequency", "").lower().strip()

            # Get multiplier (default to 1 for unknown frequencies)
            multiplier = FREQUENCY_MULTIPLIERS.get(frequency, 1)

            annual_amount = amount * multiplier
            total += annual_amount

            logger.debug(
                f"Scheme {scheme.get('scheme_id')}: "
                f"{amount} x {multiplier} ({frequency}) = {annual_amount}"
            )

        return int(total)

    def _detect_stacks(
        self,
        final_schemes: List[Dict[str, Any]],
        profile: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Detect matching stacks and show progress toward completing them.

        Args:
            final_schemes: List of final scheme dicts after conflict resolution
            profile: User profile for generating unlock hints

        Returns:
            List of stack detection results
        """
        stacks_detected = []
        final_scheme_ids = {s.get("scheme_id") for s in final_schemes}

        for stack in self.stacking_map.get("stacks", []):
            stack_id = stack.get("stack_id", "")
            stack_name = stack.get("name", stack_id)
            stack_schemes = set(stack.get("schemes", []))
            prereq_docs = stack.get("prerequisite_docs", [])

            if not stack_schemes:
                continue

            # Find matched and missing schemes
            matched_schemes = final_scheme_ids & stack_schemes
            missing_schemes = stack_schemes - final_scheme_ids

            # Only include stacks with at least 1 match
            if not matched_schemes:
                continue

            is_complete = len(missing_schemes) == 0

            # Generate unlock hint for incomplete stacks
            unlock_hint = ""
            if not is_complete:
                unlock_hint = self._generate_unlock_hint(
                    missing_schemes=list(missing_schemes),
                    prereq_docs=prereq_docs,
                    profile=profile
                )

            stack_result = {
                "stack_id": stack_id,
                "stack_name": stack_name,
                "stack_name_hi": stack.get("name_hi", ""),
                "description": stack.get("description", ""),
                "matched_schemes": list(matched_schemes),
                "total_in_stack": len(stack_schemes),
                "is_complete": is_complete,
                "missing_schemes": list(missing_schemes),
                "unlock_hint": unlock_hint,
                "combined_benefit": stack.get("combined_benefit", ""),
                "target_profile": stack.get("target_profile", ""),
            }

            stacks_detected.append(stack_result)

            logger.info(
                f"Stack {stack_id}: {len(matched_schemes)}/{len(stack_schemes)} "
                f"{'COMPLETE' if is_complete else 'partial'}"
            )

        # Sort by completeness (complete first) then by match count
        stacks_detected.sort(
            key=lambda s: (-int(s["is_complete"]), -len(s["matched_schemes"]))
        )

        return stacks_detected

    def _generate_unlock_hint(
        self,
        missing_schemes: List[str],
        prereq_docs: List[str],
        profile: Dict[str, Any]
    ) -> str:
        """
        Generate document suggestions to unlock missing schemes.

        Args:
            missing_schemes: List of missing scheme IDs
            prereq_docs: List of prerequisite documents for the stack
            profile: User profile

        Returns:
            Human-readable unlock hint
        """
        # Get user's available documents
        user_docs = set()
        for member in profile.get("family_members", []):
            user_docs.update(member.get("documents_held", []))

        # Find missing prerequisite documents
        missing_docs = [doc for doc in prereq_docs if doc not in user_docs]

        # Check document_unlocks for high-value documents
        high_value_docs = []
        for unlock in self.stacking_map.get("document_unlocks", []):
            doc = unlock.get("document", "")
            if doc in missing_docs and unlock.get("priority") == "high":
                high_value_docs.append(doc)

        # Build hint
        hints = []

        if high_value_docs:
            doc_display = self._resolve_doc_names(high_value_docs[:3])  # Limit to 3
            hints.append(f"Get {', '.join(doc_display)} to unlock more schemes")

        if missing_schemes:
            scheme_display = self._resolve_scheme_names(missing_schemes[:2])  # Limit to 2
            hints.append(f"Missing: {', '.join(scheme_display)}")

        return ". ".join(hints) if hints else ""

    def process(
        self,
        eligible_schemes: List[Dict[str, Any]],
        profile: Dict[str, Any]
    ) -> AgentResponse:
        """
        Process eligible schemes: resolve conflicts, detect stacks, calculate benefits.

        Args:
            eligible_schemes: List of eligible scheme dicts from EligibilityAgent
            profile: User profile dict

        Returns:
            AgentResponse with final_schemes, total_annual_benefit,
            conflicts_resolved, stacks_detected
        """
        try:
            # Store eligible_schemes for use by resolver methods
            self.eligible_schemes = eligible_schemes

            # Handle empty input
            if not eligible_schemes:
                return AgentResponse.success(
                    data={
                        "final_schemes": [],
                        "total_annual_benefit": 0,
                        "conflicts_resolved": [],
                        "stacks_detected": []
                    },
                    message="No eligible schemes to process"
                )

            logger.info(f"Processing {len(eligible_schemes)} eligible schemes")

            # Step 1: Build conflict graph from stacking_map
            conflict_graph = self._build_conflict_graph()

            # Step 2: Merge scheme.conflicts_with fields
            conflict_graph = self._merge_scheme_conflicts(eligible_schemes, conflict_graph)

            logger.debug(
                f"Conflict graph has {len(conflict_graph)} entries "
                f"with {sum(len(v) for v in conflict_graph.values())//2} unique conflicts"
            )

            # Step 3: Resolve per-member conflicts
            final_schemes, conflicts_resolved = self._resolve_conflicts(
                eligible_schemes, conflict_graph
            )

            logger.info(
                f"Conflict resolution: {len(eligible_schemes)} -> {len(final_schemes)} schemes, "
                f"{len(conflicts_resolved)} conflicts resolved"
            )

            # Step 4: Calculate total annual benefit
            total_annual_benefit = self._calculate_total_annual_benefit(final_schemes)

            # Step 5: Detect matching stacks
            stacks_detected = self._detect_stacks(final_schemes, profile)

            logger.info(
                f"Stacking complete: {len(final_schemes)} schemes, "
                f"Rs {total_annual_benefit:,} annual benefit, "
                f"{len(stacks_detected)} stacks detected"
            )

            return AgentResponse.success(
                data={
                    "final_schemes": final_schemes,
                    "total_annual_benefit": total_annual_benefit,
                    "conflicts_resolved": conflicts_resolved,
                    "stacks_detected": stacks_detected
                },
                message=f"Processed {len(eligible_schemes)} schemes: "
                        f"{len(final_schemes)} final, {len(conflicts_resolved)} conflicts resolved"
            )

        except Exception as e:
            logger.error(f"Stacking agent error: {e}", exc_info=True)
            return AgentResponse.error(f"Stacking processing failed: {str(e)}")
