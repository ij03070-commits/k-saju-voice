"""The free room's top strip has to fit a phone.

On a 390 px screen the badge and the sentence were fighting for one row: the
badge was squeezed into a 47 px column and broke into five stacked lines while
the sentence ran past the right edge of the screen ("…your first questi"). Text
that is cut is text the visitor never reads, so under 560 px the strip stacks —
the badge on its own line, the clock sentence under it, wrapping if it must.
"""

from __future__ import annotations

import re


def test_the_strip_stacks_its_two_lines_on_a_phone(client):
    styles = client.get("/static/styles.css").text

    # The badge and the clock are still one strip with two parts.
    for rule in (".demo-strip {", ".demo-strip .ds-tag", ".demo-strip .ds-meter"):
        assert rule in styles, rule

    # A phone gets a column, not a row that must fit both.
    mobile = re.search(r"@media \(max-width: 560px\) \{\s*\.demo-strip \{([^}]*)\}", styles)
    assert mobile, "no phone rule for the free room's strip"
    assert "flex-direction: column" in mobile.group(1), mobile.group(1)

    # And the sentence may wrap there instead of running off the right edge.
    meter_rules = re.findall(r"\.demo-strip \.ds-meter \{([^}]*)\}", styles)
    assert any("white-space: normal" in rule for rule in meter_rules), meter_rules
    assert any("overflow-wrap: anywhere" in rule for rule in meter_rules), meter_rules


def test_the_strip_keeps_one_row_on_a_desk(client):
    """The desk has the width for both, and a steady line keeps the clock from
    jumping as the seconds tick — only the phone rule relaxes it."""
    styles = client.get("/static/styles.css").text
    base = re.search(r"\n\.demo-strip \.ds-meter \{([^}]*)\}", styles)
    assert base, "the strip's own meter rule is gone"
    assert "white-space: nowrap" in base.group(1), base.group(1)
