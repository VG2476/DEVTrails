import re

import pytest

from services.texts import LANGUAGES, TEXTS

BLOCKS = {"en": (0, 0), "kn": (0x0C80, 0x0CFF), "hi": (0x0900, 0x097F), "ta": (0x0B80, 0x0BFF), "te": (0x0C00, 0x0C7F)}


@pytest.mark.parametrize("kind", [k for k in TEXTS if k != "welcome"])  # the welcome lists every language
def test_complete_and_not_mixed(kind):
    texts = TEXTS[kind]
    assert set(texts) == set(LANGUAGES)
    fields = {lang: sorted(re.findall(r"{(\w+)}", t)) for lang, t in texts.items()}
    assert all(f == fields["en"] for f in fields.values()), fields
    for lang, t in texts.items():
        low, high = BLOCKS[lang]
        strays = [c for c in t if 0x0900 <= ord(c) <= 0x0D7F and not low <= ord(c) <= high and c != "।"]
        assert not strays, (lang, strays)
        if lang != "en":
            assert any(low <= ord(c) <= high for c in t), f"{lang} isn't translated"
