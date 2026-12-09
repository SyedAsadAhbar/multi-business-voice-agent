"""Per-call state, shared by every agent and tool during one call.

It is passed to AgentSession(userdata=...), and tools read it as
`context.userdata`. This is how a shared tool knows which business it is
working for, without a separate copy of the tool per business.
"""

from __future__ import annotations

from dataclasses import dataclass

from business_config import BusinessConfig


@dataclass
class CallData:
    business: BusinessConfig
    called_phone: str | None = None
    caller_phone: str | None = None
    silence_count: int = 0
