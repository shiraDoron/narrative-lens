"""Define paired prompt interventions and canonical mask parsing."""
import json
import re

from neutralization.template_structure import FIELDS


def settings(metadata):
    original = metadata["prompt"]
    # Use the exact list formatting recorded in the archived system prompt.
    start, end = original.index("topic, claim"), original.index(". Default")
    first, last = original[:start], original[end:]
    reverse = first + ", ".join(reversed(FIELDS)) + last
    aliases = dict(zip(FIELDS, ("subject_matter", "main_assertion", "author_position", "additional_assertions",
                                "principles", "participants", "accountability", "cause_effect", "presentation",
                                "justification", "caveats", "closing_claim", "assertion_order"), strict=True))
    # Rename the requested JSON keys without changing the natural-language field definitions.
    alias_prompt = first + ", ".join(aliases.values()) + last + "\nKey mapping: " + json.dumps(aliases)
    grammar = metadata["grammar"]
    alias_grammar = re.sub(r"\b(" + "|".join(FIELDS) + r")\b", lambda m: aliases[m[0]], grammar)
    return {
        "baseline": (original, grammar, {}),
        "reverse_prompt_order": (reverse, grammar, {}),
        "renamed_keys": (alias_prompt, alias_grammar, aliases),
        "rephrased_null_rule": (original.replace(
            "Default to null unless the passage supports\nthe specific field.",
            "Fill a field only if that field is supported by the passage. Otherwise return null."), grammar, {}),
        "few_shot_input": (original, grammar, {}),
    }


def normalize(raw, text, aliases):
    data = json.loads(raw)
    lookup = aliases or {f: f for f in FIELDS}
    if set(data) != set(lookup.values()):
        raise ValueError("Extraction schema mismatch")
    pattern = re.compile(r"\b[\wג€™'-]+\b")
    source_units = [tuple(pattern.findall(t.casefold())) for t in re.split(r"[.!?]+", text)
                    if len(pattern.findall(t)) >= 5]
    out = {}
    for f, alias in lookup.items():
        v = data[alias]
        if v is None:
            out[f] = False
            continue
        v = " ".join(v.split()).strip(" \t.;")
        units = tuple(pattern.findall(v.casefold()))
        copied = any(units[i:i+len(s)] == s for s in source_units for i in range(len(units)-len(s)+1))
        out[f] = bool(v and v.casefold() not in {"-", "n/a", "none", "not stated", "not applicable", "unavailable"}
                      and not copied)
    return out
