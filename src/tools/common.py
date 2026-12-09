"""Tools every business can use. Each tool reads the current business from
context.userdata, so one function serves every business.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from livekit.agents import RunContext, function_tool

import knowledge_base
from business_config import PROJECT_ROOT, BusinessConfig, HoursConfig
from call_data import CallData

logger = logging.getLogger("tools.common")

DATA_DIR = PROJECT_ROOT / "data"
DAY_NAMES = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]


# ---------- helpers ----------


def save_record(business: BusinessConfig, kind: str, record: dict) -> None:
    """Append one JSON line to data/<business>/<kind>.jsonl (kept apart per business)."""
    path: Path = DATA_DIR / business.slug / f"{kind}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    record["created_at"] = datetime.now().isoformat(timespec="seconds")
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def local_now(hours: HoursConfig) -> datetime:
    return datetime.now(ZoneInfo(hours.timezone))


def is_open(hours: HoursConfig, now: datetime | None = None) -> bool:
    now = now or local_now(hours)
    return (
        now.weekday() in hours.days and hours.open_hour <= now.hour < hours.close_hour
    )


def describe_hours(hours: HoursConfig) -> str:
    days = ", ".join(DAY_NAMES[d] for d in hours.days)
    return f"{days}, {hours.open_hour}:00 to {hours.close_hour}:00 ({hours.timezone})"


def _normalize_slot(time: str) -> str:
    """'11 am', '11:00 AM' and '11AM' all become '11 AM'."""
    t = time.upper().replace(":00", "").replace(".", "").strip()
    if t.endswith(("AM", "PM")) and " " not in t:
        t = t[:-2] + " " + t[-2:]
    return t


# ---------- tools ----------


@function_tool
async def search_knowledge_base(context: RunContext[CallData], query: str) -> str:
    """Look up an answer about the business: services, policies, location, safety, payment, and similar.

    Args:
        query: The caller's question in a few words.
    """
    business = context.userdata.business
    kb = business.knowledge_base
    if not kb.enabled:
        return "No knowledge base is set up. Say you don't know and offer to take a message."

    results = knowledge_base.search(kb.path, query, kb.min_score)
    logger.info(
        f"kb search business={business.slug} query={query!r} hits={len(results)}"
    )
    if not results:
        return (
            "No answer found. Tell the caller you don't have that information "
            "and offer to have a team member call them back. Do not guess."
        )
    return "\n".join(f"Q: {r.question}\nA: {r.answer}" for r in results)


@function_tool
async def save_lead(
    context: RunContext[CallData], name: str, phone: str, reason: str, notes: str = ""
) -> str:
    """Save the caller as a lead once you know their name, phone number, and reason for calling.

    Args:
        name: Caller's full name.
        phone: Caller's phone number, digits only.
        reason: Why they are calling, for example "mice in garage" or "teeth cleaning".
        notes: Extra details worth passing on to the team.
    """
    business = context.userdata.business
    save_record(
        business,
        "leads",
        {"name": name, "phone": phone, "reason": reason, "notes": notes},
    )
    logger.info(f"saved lead business={business.slug} name={name}")
    return "Lead saved. Don't mention this to the caller; just keep helping them."


@function_tool
async def book_appointment(
    context: RunContext[CallData],
    name: str,
    phone: str,
    service: str,
    date: str,
    time: str,
    address: str = "",
) -> str:
    """Book an appointment. Only call this after reading the details back and the caller confirming them.

    Args:
        name: Caller's full name.
        phone: Caller's phone number, digits only.
        service: What the appointment is for, for example inspection or cleaning.
        date: Date in YYYY-MM-DD format.
        time: Time slot, for example 9 AM.
        address: Service address, only for businesses that visit the caller.
    """
    business = context.userdata.business
    booking = business.booking

    try:
        day = datetime.strptime(date, "%Y-%m-%d").date()
    except ValueError:
        return "The date wasn't understood. Ask the caller for the date again."
    if day < local_now(business.hours).date():
        return "That date is in the past. Ask for a future date."
    if day.weekday() not in business.hours.days:
        return f"We're closed on {DAY_NAMES[day.weekday()]}s. We're open {describe_hours(business.hours)}."

    slot = _normalize_slot(time)
    if booking.slots and slot not in booking.slots:
        return f"{time} isn't available. Offer one of: {', '.join(booking.slots)}."
    if booking.services:
        # Accept "free inspection" for "inspection", "teeth cleaning" for "cleaning", ...
        match = next((s for s in booking.services if s in service.lower()), None)
        if match is None:
            return f"We don't book '{service}'. Bookable services: {', '.join(booking.services)}."
        service = match
    if booking.require_address and not address.strip():
        return (
            "An address is required for a visit. Ask the caller for the full address."
        )

    booking_id = f"{business.slug[:2].upper()}-{datetime.now().strftime('%H%M%S')}"
    save_record(
        business,
        "bookings",
        {
            "booking_id": booking_id,
            "name": name,
            "phone": phone,
            "service": service.lower(),
            "date": date,
            "time": slot,
            "address": address,
        },
    )
    logger.info(f"booked business={business.slug} id={booking_id} {date} {slot}")
    return f"Booked. Reference {booking_id}, {day.strftime('%A %B %d')} at {slot}."


@function_tool
async def get_current_time(context: RunContext[CallData]) -> str:
    """Get the business's current local date and time, and whether it is open right now."""
    hours = context.userdata.business.hours
    now = local_now(hours)
    status = "open" if is_open(hours, now) else "closed"
    return (
        f"It is {now.strftime('%A %Y-%m-%d %I:%M %p')} local time. "
        f"The business is {status} now. Hours: {describe_hours(hours)}."
    )
