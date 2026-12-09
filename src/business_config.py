"""Load and validate the business YAML files in configs/businesses/.

Each business ("tenant") is one YAML file. At startup we:
  1. read configs/_defaults.yaml (settings every business shares),
  2. deep-merge each business file on top of it (the business wins),
  3. validate the result with Pydantic, so a typo fails at startup, not mid-call,
  4. index every business by its phone numbers, for routing.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

logger = logging.getLogger("business_config")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = PROJECT_ROOT / "configs"
BUSINESS_DIR = CONFIG_DIR / "businesses"


# ---------- Schema: what a business YAML may contain ----------


class VoiceConfig(BaseModel):
    """Ears, brain, and mouth. Model names are LiveKit Inference IDs."""

    stt_model: str
    llm_model: str
    tts_model: str
    tts_voice: str
    keyterms: list[str] = Field(default_factory=list)


class HoursConfig(BaseModel):
    timezone: str = "America/New_York"
    open_hour: int = 8  # 24-hour clock
    close_hour: int = 18
    days: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4])  # 0 = Monday


class BookingConfig(BaseModel):
    slots: list[str] = Field(default_factory=list)  # e.g. ["9 AM", "11 AM"]
    services: list[str] = Field(default_factory=list)
    require_address: bool = False  # on-site visit (pest control) vs. in-office (dental)


class TransferConfig(BaseModel):
    """Hand the caller to a real person over the phone (SIP transfer)."""

    enabled: bool = False
    phone: str | None = None
    message: str = "Please hold while I connect you."


class KnowledgeBaseConfig(BaseModel):
    enabled: bool = False
    path: str = ""  # folder under the project root that holds faq.json
    min_score: float = 0.34  # below this, the search reports "no answer"


class SilenceConfig(BaseModel):
    prompt: str = "Are you still there?"
    goodbye: str = "It seems we got disconnected. Goodbye!"


class SpecialistConfig(BaseModel):
    """A second agent the receptionist can hand the call to."""

    id: str  # becomes the tool name transfer_to_<id>
    name: str
    handoff_when: str  # tells the LLM when to transfer
    instructions: str
    tools: list[str] = Field(default_factory=list)


class BusinessConfig(BaseModel):
    slug: str
    name: str
    phone_numbers: list[str]
    agent_name: str
    greeting: str
    instructions: str
    shared_rules: str = ""
    voice: VoiceConfig
    hours: HoursConfig = Field(default_factory=HoursConfig)
    booking: BookingConfig = Field(default_factory=BookingConfig)
    transfer: TransferConfig = Field(default_factory=TransferConfig)
    knowledge_base: KnowledgeBaseConfig = Field(default_factory=KnowledgeBaseConfig)
    silence: SilenceConfig = Field(default_factory=SilenceConfig)
    tools: list[str] = Field(default_factory=list)
    specialists: list[SpecialistConfig] = Field(default_factory=list)
    # Free-form data for business-specific tools (price lists, insurance plans, ...)
    settings: dict[str, Any] = Field(default_factory=dict)


# ---------- Loading ----------


def normalize_phone(phone: str) -> str:
    """Turn '+1 (555) 000-0001' or '5550000001' into '+15550000001'."""
    digits = re.sub(r"\D", "", phone)
    if len(digits) == 10:  # US number without country code
        digits = "1" + digits
    return "+" + digits


def deep_merge(base: dict, override: dict) -> dict:
    """Merge override into base, recursing into nested dicts."""
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_businesses(
    business_dir: Path = BUSINESS_DIR,
    defaults_file: Path = CONFIG_DIR / "_defaults.yaml",
) -> dict[str, BusinessConfig]:
    """Load every business YAML and return {normalized phone number: config}."""
    defaults = yaml.safe_load(defaults_file.read_text(encoding="utf-8")) or {}
    by_phone: dict[str, BusinessConfig] = {}

    for path in sorted(business_dir.glob("*.yaml")):
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        config = BusinessConfig.model_validate(deep_merge(defaults, raw))
        for phone in config.phone_numbers:
            number = normalize_phone(phone)
            if number in by_phone:
                raise ValueError(
                    f"{number} is claimed by both {by_phone[number].slug} and {config.slug}"
                )
            by_phone[number] = config
        logger.info(f"loaded business {config.slug} for {config.phone_numbers}")

    return by_phone
