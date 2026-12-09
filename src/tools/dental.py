"""Tools only the dental clinic uses. The insurance list comes from its YAML `settings`."""

from __future__ import annotations

from livekit.agents import RunContext, function_tool

from call_data import CallData


@function_tool
async def check_insurance(context: RunContext[CallData], provider: str) -> str:
    """Check whether the clinic accepts the caller's dental insurance.

    Args:
        provider: Insurance company name, for example Delta Dental.
    """
    accepted: list[str] = context.userdata.business.settings["accepted_insurance"]
    wanted = provider.lower().strip()
    for plan in accepted:
        if wanted in plan.lower() or plan.lower() in wanted:
            return f"Yes, we accept {plan}. Remind them to bring their insurance card."
    return (
        f"{provider} is not on our accepted list ({', '.join(accepted)}). "
        "We can still see them as a self-pay patient, with a fifteen percent discount."
    )
