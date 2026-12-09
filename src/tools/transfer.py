"""Hand the caller to a real person on the phone ("cold transfer").

LiveKit moves the caller's phone leg to the business's human line with a SIP
REFER. This only works on a real phone call; on a test call there is no phone
leg to move, so the tool tells the agent to take a message instead.
"""

from __future__ import annotations

import asyncio
import logging

from livekit import api, rtc
from livekit.agents import RunContext, function_tool, get_job_context

from business_config import normalize_phone
from call_data import CallData
from tools.common import describe_hours, is_open

logger = logging.getLogger("tools.transfer")

_background_tasks: set[asyncio.Task] = set()


def _find_phone_caller(room: rtc.Room) -> rtc.RemoteParticipant | None:
    for participant in room.remote_participants.values():
        if participant.kind == rtc.ParticipantKind.PARTICIPANT_KIND_SIP:
            return participant
    return None


@function_tool
async def transfer_to_human(context: RunContext[CallData], reason: str) -> str:
    """Transfer the caller to a real team member, when they ask for a person or you can't help them.

    Args:
        reason: Short reason for the transfer, for example "billing question".
    """
    business = context.userdata.business
    transfer = business.transfer
    logger.info(f"transfer requested business={business.slug} reason={reason!r}")

    if not transfer.enabled or not transfer.phone:
        return "Transfers aren't available. Offer to take a message: save a lead with their question."

    if not is_open(business.hours):
        return (
            f"The office is closed now. Hours are {describe_hours(business.hours)}. "
            "Tell the caller, and offer to take a message so a team member calls back."
        )

    job = get_job_context()
    caller = _find_phone_caller(job.room)
    if caller is None:
        return (
            "This is a test call with no phone line, so a live transfer isn't possible. "
            "Tell the caller a team member will call them back, and save a lead with their question."
        )

    async def transfer_after_speaking() -> None:
        # Wait until the agent has finished saying the transfer message.
        await context.speech_handle.wait_for_playout()
        try:
            await job.api.sip.transfer_sip_participant(
                api.TransferSIPParticipantRequest(
                    room_name=job.room.name,
                    participant_identity=caller.identity,
                    transfer_to=f"tel:{normalize_phone(transfer.phone)}",
                    play_dialtone=False,
                )
            )
            logger.info(f"transferred caller to {transfer.phone}")
        except (api.SipCallError, api.ServerError) as e:
            logger.error(f"transfer failed: {e}")
            context.session.say(
                "Sorry, I couldn't connect you right now. A team member will call you back."
            )

    task = asyncio.create_task(transfer_after_speaking())
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)

    return f'Say exactly: "{transfer.message}" and nothing else. The transfer starts when you finish.'
