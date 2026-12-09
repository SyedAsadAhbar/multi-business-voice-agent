"""Decide which business a call belongs to, from the number the caller dialed.

The dialed number is looked for in three places, in order:
  1. Job metadata  {"called_phone": "+1..."}  (set by a dispatch rule or `lk dispatch create`)
  2. The SIP caller's attribute `sip.trunkPhoneNumber`  (set by LiveKit on real phone calls)
  3. The TEST_CALLED_PHONE environment variable  (local testing with `lk agent console`)

If the number belongs to no business we return None and the call is ended
("fail closed"): a dental clinic must never answer a pest control call.
"""

from __future__ import annotations

import json
import logging
import os

from livekit import rtc

from business_config import BusinessConfig, normalize_phone

logger = logging.getLogger("routing")


def phone_from_metadata(metadata: str | None) -> str | None:
    """Read called_phone from a JSON metadata string."""
    if not metadata:
        return None
    try:
        data = json.loads(metadata)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    return data.get("called_phone")


def phone_from_sip(participant: rtc.RemoteParticipant | None) -> str | None:
    """On a real phone call, LiveKit stores the dialed number on the caller."""
    if (
        participant is None
        or participant.kind != rtc.ParticipantKind.PARTICIPANT_KIND_SIP
    ):
        return None
    return participant.attributes.get("sip.trunkPhoneNumber")


def find_called_phone(
    job_metadata: str | None, participant: rtc.RemoteParticipant | None
) -> tuple[str | None, str]:
    """Return (dialed number, where it came from)."""
    if phone := phone_from_metadata(job_metadata):
        return phone, "job_metadata"
    if phone := phone_from_sip(participant):
        return phone, "sip"
    if phone := os.getenv("TEST_CALLED_PHONE"):
        return phone, "env"
    return None, "none"


def resolve_business(
    called_phone: str | None, businesses: dict[str, BusinessConfig]
) -> BusinessConfig | None:
    """Look up the business that owns the dialed number."""
    if not called_phone:
        logger.error("[routing_blocked] reason=missing_called_phone")
        return None
    business = businesses.get(normalize_phone(called_phone))
    if business is None:
        logger.error(
            f"[routing_blocked] reason=unknown_number called_phone={called_phone}"
        )
    return business
