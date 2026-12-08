"""Amounts in the units that matter for your billing mode.

A pay-per-token (API) user pays list price, so a saving is a dollar
figure. A Pro, Max or Ultra user pays a flat fee and is limited by usage
windows, so a dollar figure means little; what matters is how much of
the weekly usage limit a change frees up.

:class:`Units` phrases one amount both ways. For a subscription it uses
``elasticity.express_in_window`` -- the share of the weekly window a
list-price dollar is worth, fitted from this machine's own statusline
usage-limit samples -- and falls back to "$X list-price equivalent"
with a hint on how to get the share when too few samples exist.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from . import elasticity as elasticity_mod
from .render.tables import format_cell

#: Shown when a subscription amount can't be given as a share of the
#: usage limits yet.
NO_LIMIT_SHARE_HINT = (
    "Log your usage-limit readings, through this tool's statusline or with "
    "'claudeglass log-usage', to see this as a share of your plan's weekly limit."
)

#: A share of the weekly limit at or above this many percent reads as
#: weeks of it ("about 2.5 weeks' worth of your usage limit"): 248.7% of
#: a limit is hard to picture. format.js's WEEKS_FROM_SHARE mirrors it.
WEEKS_FROM_SHARE = 200.0


@dataclass(frozen=True, slots=True)
class Amount:
    """One amount, phrased for the billing mode. ``primary`` leads;
    ``secondary`` is the same amount in the other unit, and ``basis``
    says how it was worked out (or how to get a better figure)."""

    primary: str
    secondary: str = ""
    basis: str = ""

    def text(self) -> str:
        return f"{self.primary} ({self.secondary})" if self.secondary else self.primary

    def phrase(self, prefix: str = "") -> str:
        """``prefix`` (e.g. ``"About "``, ``"At most "``) joined to
        :meth:`text`, without doubling "about" when ``primary`` already
        opens with it -- a subscription's weekly-limit share always
        reads "about X% of your weekly usage limit" (see
        :meth:`Units.money`), so a caller that also wants to say "about"
        would otherwise produce "About about X%...". ``prefix`` is
        expected to carry its own trailing separator (e.g. ``"About "``,
        matching every caller in this codebase); one is inserted for a
        bare word so ``phrase("About")`` also works."""
        text = self.text()
        if not prefix:
            return text
        if prefix.strip().rstrip(".").lower() == "about" and text.lower().startswith("about "):
            return text
        joiner = "" if prefix[-1:] in (" ", "-", "‑") else " "
        return f"{prefix}{joiner}{text}"


@dataclass(frozen=True, slots=True)
class Units:
    billing_mode: str = "api"
    currency: str = "USD"
    elasticity: "elasticity_mod.ElasticityStats | None" = None

    def money(self, usd: float, *, period: str = "") -> Amount | None:
        """``usd`` (a list-price amount over ``period``, e.g. "over 30
        days") phrased for the billing mode. ``None`` for a non-positive
        or non-finite amount."""
        if not isinstance(usd, (int, float)) or not math.isfinite(usd) or usd <= 0:
            return None
        suffix = f" {period}" if period else ""
        dollars = format_cell(usd, "money", self.currency)
        if self.billing_mode != "subscription":
            return Amount(primary=f"{dollars}{suffix}", basis="at list price")
        share = (
            elasticity_mod.express_in_window(usd, self.elasticity) if self.elasticity is not None else None
        )
        if share is None:
            return Amount(
                primary=f"{dollars} list-price equivalent{suffix}",
                basis=NO_LIMIT_SHARE_HINT,
            )
        if share >= WEEKS_FROM_SHARE:
            primary = f"about {share / 100:.1f} weeks' worth of your usage limit{suffix}"
        else:
            primary = f"about {_share_text(share)} of your weekly usage limit{suffix}"
        return Amount(
            primary=primary,
            secondary=f"{dollars} list-price equivalent",
            basis="from your own usage-limit readings against the tokens used between them",
        )

    def money_text(self, usd: float, *, prefix: str = "") -> str:
        """A one-line amount that is never empty, for an inline spot
        (a table cell, a ``f"...{...}"`` clause) that used to interpolate
        a raw ``f"${usd:.2f}"``: :meth:`money`'s full text when ``usd``
        is phraseable, otherwise the plain currency-suffixed number
        (``"0.00 USD"``, never a bare ``$``) for zero, negative or
        non-finite amounts a recommendation's own prose still needs to
        state (e.g. "$0.00 saved" reads oddly, but a per-session cost
        column has to show a zero row). ``prefix`` (e.g. ``"about "``) is
        joined via :meth:`Amount.phrase`, so a caller building a sentence
        like "would have saved about {...}" doesn't double a
        subscription's own "about X% of your weekly usage limit" into
        "saved about about X%..." (finding F3) -- dropped silently for
        the zero/negative/non-finite fallback, which is a bare figure a
        caller's own sentence already hedges some other way."""
        amount = self.money(usd)
        if amount is not None:
            return amount.phrase(prefix)
        value = float(usd) if isinstance(usd, (int, float)) and math.isfinite(usd) else 0.0
        return format_cell(value, "money", self.currency)

    def money_cell(self, usd: float) -> str:
        """A short amount for a table cell, where :meth:`money`'s sentence
        would wrap a column into a tall stack: "222.4% (202.33 USD)" on a
        plan with a known share of the weekly limit, else the plain
        figure. Always a share, never weeks, so a column's rows compare.
        "none" for a zero, negative or non-finite amount."""
        if not isinstance(usd, (int, float)) or not math.isfinite(usd) or usd <= 0:
            return "none"
        dollars = format_cell(usd, "money", self.currency)
        if self.billing_mode != "subscription" or self.elasticity is None:
            return dollars
        share = elasticity_mod.express_in_window(usd, self.elasticity)
        return dollars if share is None else f"{_share_text(share)} ({dollars})"

    def basis(self) -> str:
        """One sentence on what amounts mean in this billing mode, for
        the line that introduces them."""
        if self.billing_mode != "subscription":
            return "Amounts are what the tokens cost at list price."
        if self.elasticity is not None and elasticity_mod.express_in_window(1.0, self.elasticity) is not None:
            return (
                "Amounts are shares of your weekly usage limit, worked out from your own usage-limit readings, "
                "with list-price equivalents alongside."
            )
        return f"Amounts are list-price equivalents, not what you are charged. {NO_LIMIT_SHARE_HINT}"


def _share_text(share: float) -> str:
    """A share of the weekly limit: two decimals below 1%, so a small
    saving doesn't read as "0.0%"; one above."""
    return f"{share:.2f}%" if share < 1 else format_cell(share, "pct")


__all__ = ["Amount", "NO_LIMIT_SHARE_HINT", "Units", "WEEKS_FROM_SHARE"]
