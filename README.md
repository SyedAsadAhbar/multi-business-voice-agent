# Multi-business voice agent (LiveKit)

One AI phone agent that answers calls for several businesses, routed by **the number the caller dialed**.
Built with [LiveKit Agents](https://docs.livekit.io/agents/) for Python on LiveKit Cloud.

| Dialed number   | Business                | Agent |
|-----------------|-------------------------|-------|
| +1 555 000 0001 | ShieldPro Pest Control  | Sarah (+ Mike, quote specialist) |
| +1 978 293 3407 (Twilio) / +1 555 000 0002 (test) | BrightSmile Dental | Emma |

Each business is a YAML file in `configs/businesses/`, with its own prompt, hours,
tools, knowledge base, and transfer line. Features: phone-number routing, knowledge
base (FAQ search), lead capture, booking, transfer to a human, specialist handoff,
silence handling, and hang-up.

**Read [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md)** for the call flow, the folder map, and why it's structured this way.

## Quick start

1. Install [uv](https://docs.astral.sh/uv/) and the [LiveKit CLI](https://docs.livekit.io/intro/basics/cli/), then sign in with `lk cloud auth`.
2. Copy `.env.example` to `.env.local` and fill in your LiveKit keys (from the dashboard: **Settings → API keys**).
3. Install and test:

   ```powershell
   uv sync
   uv run pytest
   ```

4. Talk to it in the terminal. `TEST_CALLED_PHONE` in `.env.local` picks the business:

   ```powershell
   lk agent console
   ```

5. Connect it to LiveKit Cloud for browser or phone calls:

   ```powershell
   lk agent dev
   ```

## Phone calls (Twilio)

The dental clinic answers a real Twilio number; pest control still uses a placeholder.
The call path is: **Twilio number → Twilio Elastic SIP trunk → LiveKit inbound trunk →
dispatch rule → `my-agent` → routed by dialed number.**

1. **Twilio:** buy a number, create an Elastic SIP trunk, set its Origination URI to your
   LiveKit SIP URI (`sip:<project-id-without-p_>.sip.livekit.cloud;transport=tcp`), and add
   the number to the trunk. Turn on **Call Transfer (SIP REFER)** for human transfer.
2. **LiveKit:** create the inbound trunk and dispatch rule from the files in `telephony/`
   (put your own number and trunk ID in them first):

   ```powershell
   lk sip inbound create telephony\inbound-trunk.json
   lk sip dispatch create telephony\dispatch-rule.json
   ```

3. **Config:** add the number to the business's `phone_numbers` in `configs/businesses/`.
4. **Run the agent under the production deployment.** Phone calls only go to production;
   plain `lk agent dev` registers under a private `dev-…` deployment, and calls just ring:

   ```powershell
   lk agent dev --deployment production
   ```

   For always-on hosting, deploy it to LiveKit Cloud with `lk agent create`.

## Testing

- `uv run pytest`: offline routing and knowledge base tests.
- `lk agent debugger start` / `say "..."` / `stop`: text conversations that show every tool call.
- `lk agent simulate text --scenarios scenarios.yaml`: full simulated calls judged by an LLM (uses paid inference).

## License

MIT. Based on LiveKit's [agent-starter-python](https://github.com/livekit-examples/agent-starter-python).
