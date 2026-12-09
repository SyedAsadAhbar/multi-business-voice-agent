"""Tools only the pest control business uses. Prices come from its YAML `settings`."""

from __future__ import annotations

from livekit.agents import RunContext, function_tool

from call_data import CallData

# Other ways callers name a pest, mapped to the price list's names.
ALIASES = {
    "ant": "ants",
    "roach": "cockroaches",
    "cockroach": "cockroaches",
    "spider": "spiders",
    "rat": "rodents",
    "mouse": "rodents",
    "mice": "rodents",
    "rodent": "rodents",
    "bed bug": "bed bugs",
    "bedbug": "bed bugs",
    "termite": "termites",
    "wasp": "wasps",
    "hornet": "wasps",
    "bee": "wasps",
    "yellow jacket": "wasps",
    "mosquito": "mosquitoes",
}


def match_pest(pest: str, prices: dict[str, float]) -> str | None:
    pest = pest.lower().strip()
    if pest in prices:
        return pest
    for alias, name in ALIASES.items():
        if alias in pest and name in prices:
            return name
    return None


@function_tool
async def get_pest_quote(
    context: RunContext[CallData], pest: str, property_size: str
) -> str:
    """Get a price estimate for a pest treatment.

    Args:
        pest: The pest, for example ants, rats, or bed bugs.
        property_size: One of small, medium, large, or commercial.
    """
    settings = context.userdata.business.settings
    prices: dict[str, float] = settings["base_prices_usd"]
    multipliers: dict[str, float] = settings["size_multipliers"]

    name = match_pest(pest, prices)
    if name is None:
        return "No standard price for that pest. Offer a free inspection so a technician can quote it."
    size = property_size.lower().strip()
    if size not in multipliers:
        return f"Ask whether the property is {', '.join(multipliers)}."

    low = round(prices[name] * multipliers[size] / 5) * 5
    high = round(low * 1.4 / 5) * 5
    return (
        f"Estimate for {name}, {size} property: {low} to {high} US dollars for the first treatment. "
        "Re-treatments within thirty days are free. The final price is set at the free inspection."
    )
