"""
Blood group rules, kept as pure functions so they are trivial to unit test and
safe to expose to the AI agent as tools.

Compatibility here is for red-cell transfusion (packed red blood cells), the
standard ABO/Rh table: O- is the universal donor, AB+ the universal recipient.
"""

BLOOD_GROUPS = ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"]
BLOOD_GROUP_CHOICES = [(g, g) for g in BLOOD_GROUPS]

# recipient -> donor groups whose red cells the recipient can safely receive
_RECEIVE_FROM = {
    "O-": ["O-"],
    "O+": ["O-", "O+"],
    "A-": ["O-", "A-"],
    "A+": ["O-", "O+", "A-", "A+"],
    "B-": ["O-", "B-"],
    "B+": ["O-", "O+", "B-", "B+"],
    "AB-": ["O-", "A-", "B-", "AB-"],
    "AB+": list(BLOOD_GROUPS),
}


def validate_group(group: str) -> str:
    group = (group or "").strip().upper()
    if group not in _RECEIVE_FROM:
        raise ValueError(f"Unknown blood group {group!r}; expected one of {', '.join(BLOOD_GROUPS)}")
    return group


def compatible_donor_groups(recipient: str) -> list[str]:
    """Donor groups a recipient can receive red cells from, preferring an exact match first."""
    recipient = validate_group(recipient)
    groups = _RECEIVE_FROM[recipient]
    return [recipient] + [g for g in groups if g != recipient]


def can_receive(recipient: str, donor: str) -> bool:
    return validate_group(donor) in _RECEIVE_FROM[validate_group(recipient)]


def recipients_for(donor: str) -> list[str]:
    """Groups that can receive red cells from this donor group."""
    donor = validate_group(donor)
    return [r for r, donors in _RECEIVE_FROM.items() if donor in donors]
