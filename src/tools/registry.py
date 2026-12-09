"""Turn the tool names written in a business YAML into real tool objects.

A business enables a tool just by listing its name under `tools:`. To add a new
tool: write the function, then add one line to TOOLS below.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from livekit.agents import llm
from livekit.agents.beta.tools import EndCallTool

from tools import common, dental, pest_control, transfer

logger = logging.getLogger("tools.registry")

# name in YAML -> function that returns the tool
TOOLS: dict[str, Callable[[], llm.Tool | llm.Toolset]] = {
    # shared by every business
    "search_knowledge_base": lambda: common.search_knowledge_base,
    "save_lead": lambda: common.save_lead,
    "book_appointment": lambda: common.book_appointment,
    "get_current_time": lambda: common.get_current_time,
    "transfer_to_human": lambda: transfer.transfer_to_human,
    # LiveKit's built-in hang-up tool: says goodbye, then ends the call
    "end_call": lambda: EndCallTool(
        extra_description="Use it only after the caller has said goodbye or has nothing else to ask."
    ),
    # business-specific
    "get_pest_quote": lambda: pest_control.get_pest_quote,
    "check_insurance": lambda: dental.check_insurance,
}


def build_tools(names: list[str]) -> list[llm.Tool | llm.Toolset]:
    """Look up each name; fail loudly at startup if a YAML names an unknown tool."""
    unknown = [name for name in names if name not in TOOLS]
    if unknown:
        raise ValueError(
            f"Unknown tool(s) in config: {unknown}. Known: {sorted(TOOLS)}"
        )
    return [TOOLS[name]() for name in names]
