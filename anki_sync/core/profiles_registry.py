"""Profile registry: metadata access and categorization for built-in and user profiles."""

from __future__ import annotations

from .constants import BUILTIN_PROFILES


def get_profile_meta(name: str, user_profiles: dict | None = None) -> dict:
    """Return metadata dict for a profile (built-in or user).
    Returns {"description": "", "category": "General", "format_hint": ""} if not found."""
    # Check built-ins first
    builtin = BUILTIN_PROFILES.get(name)
    if builtin and "meta" in builtin:
        return builtin["meta"]
    # Check user profiles
    if user_profiles:
        user = user_profiles.get(name)
        if user and "meta" in user:
            return user["meta"]
    # Default fallback
    return {"description": "", "category": "General", "format_hint": ""}


def get_profile_categories(user_profiles: dict | None = None) -> dict[str, list[str]]:
    """Return {category: [profile_names]} for all profiles (built-ins + user), sorted."""
    cats: dict[str, list[str]] = {}

    def add(name: str, meta: dict):
        cat = meta.get("category", "General") or "General"
        cats.setdefault(cat, []).append(name)

    for name, prof in BUILTIN_PROFILES.items():
        if "meta" in prof:
            add(name, prof["meta"])
    if user_profiles:
        for name, prof in user_profiles.items():
            if "meta" in prof:
                add(name, prof["meta"])
    # Sort profiles within each category
    for cat in cats:
        cats[cat].sort()
    return cats


def get_all_profile_names(user_profiles: dict | None = None) -> list[str]:
    """All profile names in display order: built-ins first (by category), then user profiles."""
    names = list(BUILTIN_PROFILES.keys())
    if user_profiles:
        for name in user_profiles:
            if name not in names:
                names.append(name)
    return names