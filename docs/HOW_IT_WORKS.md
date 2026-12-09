# How it works

One voice agent program answers phone calls for **several businesses**. Which
business answers depends on **the number the caller dialed**. Today there are two:

| Dialed number   | Business               | Receptionist | Extra                          |
|-----------------|------------------------|--------------|--------------------------------|
| +1 555 000 0001 | ShieldPro Pest Control | Sarah        | hands price questions to Mike  |
| +1 555 000 0002 | BrightSmile Dental     | Emma         | checks dental insurance        |

(The numbers are placeholders. Replace them with real numbers from LiveKit SIP.)

## The call flow

```
Caller dials +1 555 000 0002
        │
        ▼
LiveKit (phone line → room) ── starts ONE agent program: src/agent.py
        │
        ▼
1. Which number was dialed?        routing.py
2. Which business owns it?         configs/businesses/dental-clinic.yaml
   (no match → hang up; never guess)
3. Build ears / brain / mouth      models + voice from that YAML
4. Start the receptionist          business_agent.py, prompt + tools from that YAML
        │
        ▼
Conversation: ears (STT) → brain (LLM, can call tools) → mouth (TTS)
```

## Folder map: what lives where, and why

```
configs/
  _defaults.yaml            Settings every business shares (models, rules, default tools)
  businesses/
    pest-control.yaml       One file per business: number, prompt, hours, tools, prices...
    dental-clinic.yaml
knowledge/
  pest-control/faq.json     Each business's FAQ, searched by the knowledge base tool
  dental-clinic/faq.json
src/
  agent.py                  Entry point: route the call, build the session, start talking
  routing.py                Find the dialed number; look up its business
  business_config.py        Load the YAML files, merge with defaults, validate
  business_agent.py         ONE receptionist class + specialists, filled in from YAML
  call_data.py              Per-call state (which business, which numbers)
  knowledge_base.py         FAQ search
  tools/
    registry.py             Tool name in YAML → real tool
    common.py               Shared tools: knowledge base, leads, booking, time
    transfer.py             Shared tool: transfer the call to a real person
    pest_control.py         Pest-only tool: get_pest_quote
    dental.py               Dental-only tool: check_insurance
tests/                      Offline tests for routing and the knowledge base
data/<business>/            Saved leads and bookings, kept apart per business (git-ignored)
```

**Why it's split this way**

- **Business details are data, not code.** Adding a third business means a new
  YAML file and an FAQ, with no new Python code and no redeploy of new code.
- **Routing is its own small file** because it is the most important decision on
  a call, and it is easy to test without making any calls.
- **YAML is validated at startup**, so a typo stops the program immediately
  instead of breaking a customer's call.
- **One agent class for all businesses** means no copied code: fix a bug once,
  and every business gets the fix.
- **Tools are switched on by name.** The YAML lists tool names, and
  `tools/registry.py` turns them into real tools. Shared tools are written once;
  business-only tools live in their own file, so a dental change can't break pest control.
- **Shared tools read the business from the call.** Each tool reads
  `context.userdata.business`, so one `book_appointment` function uses each
  business's own time slots, services, and hours.

## How the dialed number is found

`routing.py` checks three places, in order:

1. **Job metadata** `{"called_phone": "+1..."}`, for calls started by a dispatch rule or `lk dispatch create`.
2. **`sip.trunkPhoneNumber`**, which LiveKit sets on the caller for real phone calls.
3. **`TEST_CALLED_PHONE`** in `.env.local`, for local testing with no phone line.

## The features

| Feature | Where | How it works |
|---|---|---|
| Knowledge base | `knowledge_base.py`, `knowledge/` | Keyword search over the business's FAQ. No match means "I don't know"; it never guesses. In production, swap in a vector database (for example Qdrant); the tool stays the same. |
| Lead capture | `tools/common.py` | `save_lead` writes to `data/<business>/leads.jsonl`. |
| Booking | `tools/common.py` | Checks date, open days, time slot, service, and address (if the business visits), then saves to `data/<business>/bookings.jsonl`. |
| Human transfer | `tools/transfer.py` | During office hours on a real phone call, LiveKit moves the caller to the business's human line (SIP transfer). Outside hours, or on a test call, it takes a message instead. |
| Specialist handoff | `business_agent.py` | Defined in YAML under `specialists`. The receptionist gets a `transfer_to_<id>` tool, and the specialist receives the conversation so far. |
| Silence handling | `agent.py` | After 15 seconds of silence it asks "Are you still there?"; after a second silence it says goodbye and ends the call. |
| Hang up | `tools/registry.py` | LiveKit's built-in `EndCallTool`: says goodbye and ends the call. |
| Current time | `tools/common.py` | Business-local time and whether it is open. |

## Adding a third business

1. Copy `configs/businesses/dental-clinic.yaml` to `configs/businesses/<name>.yaml` and edit it.
2. Add `knowledge/<name>/faq.json`.
3. Only if it needs a tool no other business has: write it in `src/tools/<name>.py` and
   add one line to `TOOLS` in `src/tools/registry.py`.
4. Run `uv run pytest` to check it loads and its number routes correctly.

## Running it

```powershell
uv run pytest                      # offline tests
lk agent console                   # talk in the terminal; business picked by TEST_CALLED_PHONE in .env.local
lk agent dev                       # connect to LiveKit Cloud for browser or phone calls
```

## What production would add

Left out to keep this small: a vector database for the knowledge base, a CRM or
database instead of `data/` files, a dashboard, language switching, metrics, and A/B tests.
