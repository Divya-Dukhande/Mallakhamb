
import json
import re
from pathlib import Path
from typing import Any


# Project paths
PROJECT_DIR = Path(__file__).resolve().parents[1]
COP_FILE = PROJECT_DIR / "data" / "cop_reference.json"


def load_cop_reference() -> dict[str, Any]:
    """Load official Mallakhamb Code of Points reference data."""
    if not COP_FILE.exists():
        raise FileNotFoundError(
            f"COP reference file not found: {COP_FILE}"
        )

    with open(COP_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def normalize_element_name(name: str) -> str:
    """Normalize an element name for deterministic Code of Points matching."""
    text = str(name).lower()
    text = text.replace("Â½", "½")
    text = re.sub(r"\([^)]*\)", "", text)
    text = text.replace("&", "and")
    return " ".join(text.split()).strip()


def get_elements(apparatus: str, action: str) -> list[dict[str, Any]]:
    """
    Retrieve official elements for an apparatus and action.

    apparatus: rope or pole
    action: mounts or dismounts (or singular mount/dismount)
    """
    data = load_cop_reference()

    apparatus = apparatus.lower().strip()
    action = action.lower().strip()
    if action == "mount":
        action = "mounts"
    elif action == "dismount":
        action = "dismounts"

    if apparatus not in data["apparatus"]:
        raise ValueError("Apparatus must be 'rope' or 'pole'.")

    if action not in ["mounts", "dismounts"]:
        raise ValueError("Action must be 'mounts' or 'dismounts'.")

    return data["apparatus"][apparatus][action]


def match_element(
    candidate_name: str,
    apparatus: str,
    action: str | None = None,
) -> dict[str, Any] | None:
    """Match a candidate skill name against official Code of Points entries."""
    clean = str(candidate_name or "").strip()
    if not clean or clean.lower() in ("unverified", "unknown", "auto", "none", "not specified"):
        return None

    target = normalize_element_name(clean)
    actions_to_search = (
        [action.lower().strip()]
        if action and action.lower().strip() in ("mount", "dismount", "mounts", "dismounts")
        else ["mounts", "dismounts"]
    )
    for act in actions_to_search:
        for element in get_elements(apparatus, act):
            if normalize_element_name(element["name"]) == target:
                return element
    return None


def get_execution_criteria() -> list[dict[str, Any]]:
    """Return official Code of Points execution criteria (page 22)."""
    return load_cop_reference().get("execution_criteria", [])


def get_minor_deductions() -> list[dict[str, Any]]:
    """Return official Code of Points minor execution deduction rules (page 22)."""
    return load_cop_reference().get("minor_execution_deductions", [])


_FAULT_COP_MAPPING: dict[str, dict[str, str]] = {
    "knee_bending": {
        "criterion_keyword": "Proper posture",
        "deduction_keyword": "Bending the palms/elbows/knees",
    },
    "elbow_bending": {
        "criterion_keyword": "Proper posture",
        "deduction_keyword": "Bending the palms/elbows/knees",
    },
    "limb_asymmetry": {
        "criterion_keyword": "Proper posture",
        "deduction_keyword": "Unnecessary separation of hands and leg",
    },
    "body_alignment_tilt": {
        "criterion_keyword": "Proper posture",
        "deduction_keyword": "Improper Body Posture",
    },
    "turning_control": {
        "criterion_keyword": "Exactness of phases during turning movements",
        "deduction_keyword": "Technically improper turning movements",
    },
    "landing_instability": {
        "criterion_keyword": "Dismount with steady and perfect landing",
        "deduction_keyword": "Improper final position",
    },
    "unessential_pause": {
        "criterion_keyword": "Controlled body movements",
        "deduction_keyword": "Unessential pause for more than 2 Seconds",
    },
    "continuity_break": {
        "criterion_keyword": "Controlled body movements",
        "deduction_keyword": "Unnecessary break in the continuity of elements",
    },
}


def lookup_cop_fault_reference(fault_key: str) -> dict[str, Any]:
    """
    Map an execution observation key to the exact MFI Code of Points criterion
    and minor-deduction reference entry (for judge review only; never auto-scored).
    """
    data = load_cop_reference()
    criteria = data.get("execution_criteria", [])
    deductions = data.get("minor_execution_deductions", [])
    mapping = _FAULT_COP_MAPPING.get(fault_key, {})

    crit_kw = mapping.get("criterion_keyword", "Proper posture").lower()
    ded_kw = mapping.get("deduction_keyword", "Improper Body Posture").lower()

    matched_crit = next(
        (c for c in criteria if crit_kw in c["criterion"].lower()),
        criteria[0] if criteria else {"criterion": "Proper posture", "cop_page": 22},
    )
    matched_ded = next(
        (d for d in deductions if ded_kw in d["rule"].lower()),
        deductions[0] if deductions else {"rule": "Improper Body Posture", "deduction": 0.10, "cop_page": 22},
    )

    return {
        "document": data.get("reference", {}).get("document", "MFI Code of Points"),
        "edition": data.get("reference", {}).get("edition", "November 2022"),
        "criterion": matched_crit["criterion"],
        "related_rule": matched_ded["rule"],
        "reference_deduction_note": f"Reference table value: {matched_ded['deduction']} (human judge decides if applicable)",
        "cop_page": matched_ded.get("cop_page", matched_crit.get("cop_page", 22)),
    }


def display_elements(apparatus, action):
    """Display official elements and their difficulty categories."""

    elements = get_elements(apparatus, action)

    print(f"\n{apparatus.upper()} - {action.upper()}")
    print("-" * 50)

    for number, element in enumerate(elements, start=1):
        print(
            f"{number}. {element['name']} "
            f"| Category: {element['category']} "
            f"| COP Page: {element['cop_page']}"
        )


if __name__ == "__main__":
    print("Loading Mallakhamb Code of Points...")

    display_elements("rope", "mounts")
    display_elements("rope", "dismounts")
    display_elements("pole", "mounts")
    display_elements("pole", "dismounts")

    print("\nCOP reference loaded successfully!")
