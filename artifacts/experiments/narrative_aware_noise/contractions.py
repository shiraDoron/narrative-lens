"""Unambiguous English contraction expansion, outside quoted passages."""
import re

FORMS={"don't":"do not","doesn't":"does not","didn't":"did not",
       "isn't":"is not","aren't":"are not","wasn't":"was not","weren't":"were not",
       "cannot":"cannot","can't":"cannot","couldn't":"could not","shouldn't":"should not",
       "wouldn't":"would not","won't":"will not","haven't":"have not","hasn't":"has not",
       "hadn't":"had not"}
PATTERN=re.compile(r"\b(?:d(?:o|oes|id)n|isn|aren|wasn|weren|can|couldn|shouldn|wouldn|won|haven|hasn|hadn)['’]t\b",re.I)


def expand(text):
    if chr(63) in text or any(q in text for q in '"“”«»'):
        return text
    def replace(match):
        raw=match.group()
        target=FORMS[raw.lower().replace('’',"'")]
        return target.upper() if raw.isupper() else target.capitalize() if raw[0].isupper() else target
    return PATTERN.sub(replace,text)


def valid(original,candidate):
    if candidate==original or chr(63) in original or any(q in original for q in '"“”«»'):
        return False
    position=0
    cursor=0
    for m in PATTERN.finditer(original):
        prefix=original[cursor:m.start()]
        if candidate[position:position+len(prefix)]!=prefix:
            return False
        position+=len(prefix)
        expected=FORMS[m.group().casefold().replace('’',"'")]
        if candidate[position:position+len(expected)].casefold()!=expected:
            return False
        position+=len(expected)
        cursor=m.end()
    return candidate[position:]==original[cursor:]
