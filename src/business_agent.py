"""The agents. There is ONE receptionist class for every business: its prompt and
tools come from the business YAML, so adding a business needs no new code.

Specialists (like the pest control quote specialist) are also defined in YAML.
The receptionist gets one handoff tool per specialist: transfer_to_<id>.
"""

from __future__ import annotations

from livekit.agents import Agent, ChatContext, RunContext, function_tool, llm

from business_config import BusinessConfig, SpecialistConfig
from call_data import CallData
from tools.common import describe_hours, local_now
from tools.registry import build_tools


def _context_block(business: BusinessConfig) -> str:
    today = local_now(business.hours).strftime("%A, %Y-%m-%d")
    return f"Today is {today}. Business hours: {describe_hours(business.hours)}."


class ReceptionistAgent(Agent):
    """First agent on every call."""

    def __init__(self, business: BusinessConfig) -> None:
        tools = build_tools(business.tools)
        tools += [make_handoff_tool(spec) for spec in business.specialists]
        super().__init__(
            instructions=(
                f"You are {business.agent_name}, the receptionist for {business.name}. "
                f"{_context_block(business)}\n\n"
                f"{business.instructions}\n\n{business.shared_rules}"
            ),
            tools=tools,
        )


class SpecialistAgent(Agent):
    """An agent the receptionist hands the call to, for one specific job."""

    def __init__(
        self, business: BusinessConfig, spec: SpecialistConfig, chat_ctx: ChatContext
    ) -> None:
        self.spec = spec
        super().__init__(
            instructions=(
                f"{spec.instructions}\n{_context_block(business)}\n\n{business.shared_rules}"
            ),
            tools=build_tools(spec.tools),
            # The conversation so far, so the caller doesn't repeat themselves.
            chat_ctx=chat_ctx,
        )

    async def on_enter(self) -> None:
        await self.session.generate_reply(
            instructions=f"Introduce yourself as {self.spec.name} and continue from what the caller already said."
        )


def make_handoff_tool(spec: SpecialistConfig) -> llm.Tool:
    """Build a transfer_to_<id> tool that hands the call to a specialist."""

    async def handoff(context: RunContext[CallData]):
        history = context.session.current_agent.chat_ctx.copy(
            exclude_instructions=True, exclude_function_call=True
        )
        specialist = SpecialistAgent(context.userdata.business, spec, history)
        return specialist, f"Transferring you to {spec.name} now."

    return function_tool(
        handoff, name=f"transfer_to_{spec.id}", description=spec.handoff_when
    )
