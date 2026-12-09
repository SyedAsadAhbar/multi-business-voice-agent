"""Entry point: one agent program that answers calls for every business.

For each call:
  1. Find the number the caller dialed        (routing.py)
  2. Look up which business owns that number   (configs/businesses/*.yaml)
  3. Build the voice pipeline from that business's settings
  4. Start that business's receptionist and greet the caller
"""

import asyncio
import logging

from dotenv import load_dotenv
from livekit import rtc
from livekit.agents import (
    AgentServer,
    AgentSession,
    JobContext,
    STTContextOptions,
    TurnHandlingOptions,
    UserStateChangedEvent,
    cli,
    inference,
    room_io,
)
from livekit.plugins import ai_coustics

from business_agent import ReceptionistAgent
from business_config import BusinessConfig, load_businesses
from call_data import CallData
from routing import find_called_phone, phone_from_metadata, resolve_business

logger = logging.getLogger("agent")

load_dotenv(".env.local")

# Load and validate every business once, at startup. A bad YAML stops the
# program here instead of failing in the middle of a customer's call.
BUSINESSES = load_businesses()

server = AgentServer()


@server.rtc_session(agent_name="my-agent")
async def entrypoint(ctx: JobContext):
    await ctx.connect()

    # ---- 1 + 2: route the call to a business ----
    caller: rtc.RemoteParticipant | None = None
    if not phone_from_metadata(ctx.job.metadata) and not ctx.is_fake_job():
        caller = await ctx.wait_for_participant()  # real call: read SIP attributes

    called_phone, source = find_called_phone(ctx.job.metadata, caller)
    business = resolve_business(called_phone, BUSINESSES)
    if business is None:
        ctx.shutdown(reason=f"no business for number {called_phone}")
        return

    ctx.log_context_fields = {"room": ctx.room.name, "business": business.slug}
    logger.info(
        f"routed call to {business.slug} (number {called_phone}, from {source})"
    )

    # ---- 3: build the voice pipeline from the business's settings ----
    session = build_session(business, called_phone, caller)
    handle_silence(session, business)

    # ---- 4: start the receptionist and greet ----
    await session.start(
        agent=ReceptionistAgent(business),
        room=ctx.room,
        room_options=room_io.RoomOptions(
            audio_input=room_io.AudioInputOptions(
                noise_cancellation=ai_coustics.audio_enhancement(
                    model=ai_coustics.EnhancerModel.QUAIL_VF_S
                ),
            ),
        ),
    )
    await session.generate_reply(instructions=business.greeting)


def build_session(
    business: BusinessConfig,
    called_phone: str | None,
    caller: rtc.RemoteParticipant | None,
) -> AgentSession[CallData]:
    voice = business.voice
    return AgentSession[CallData](
        userdata=CallData(
            business=business,
            called_phone=called_phone,
            caller_phone=caller.attributes.get("sip.phoneNumber") if caller else None,
        ),
        stt=inference.STT(model=voice.stt_model),  # Ears
        llm=inference.LLM(model=voice.llm_model),  # Brain
        tts=inference.TTS(model=voice.tts_model, voice=voice.tts_voice),  # Mouth
        stt_context_options=STTContextOptions(
            keyterms=voice.keyterms, keyterm_detection={"enabled": True}
        ),
        turn_handling=TurnHandlingOptions(
            turn_detection=inference.TurnDetector(),
            preemptive_generation={"enabled": True},
        ),
        expressive=True,
        user_away_timeout=15.0,  # seconds of silence before the caller counts as "away"
    )


def handle_silence(session: AgentSession[CallData], business: BusinessConfig) -> None:
    """First silence: ask if they're still there. Second: say goodbye and hang up."""

    async def say_goodbye_and_end() -> None:
        await session.say(business.silence.goodbye, allow_interruptions=False)
        session.shutdown()

    @session.on("user_state_changed")
    def on_user_state_changed(ev: UserStateChangedEvent) -> None:
        data = session.userdata
        if ev.new_state == "speaking":
            data.silence_count = 0
        elif ev.new_state == "away":
            data.silence_count += 1
            if data.silence_count == 1:
                session.say(business.silence.prompt)
            else:
                asyncio.create_task(say_goodbye_and_end())  # noqa: RUF006


if __name__ == "__main__":
    cli.run_app(server)
