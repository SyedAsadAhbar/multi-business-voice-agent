# Multi-business voice agent (LiveKit)

One AI phone agent that answers calls for several businesses, routed by **the number the caller dialed**.
Built with [LiveKit Agents](https://docs.livekit.io/agents/) for Python on LiveKit Cloud.

| Dialed number   | Business                | Agent |
|-----------------|-------------------------|-------|
| +1 555 000 0001 | ShieldPro Pest Control  | Sarah (+ Mike, quote specialist) |
| +1 555 000 0002 | BrightSmile Dental      | Emma |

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

## Phone numbers

The numbers in the YAML files are placeholders. To take real calls, get numbers through
[LiveKit telephony](https://docs.livekit.io/telephony/), dispatch calls to the agent named
`my-agent`, and put each real number in its business's `phone_numbers` list.

## Testing

- `uv run pytest`: offline routing and knowledge base tests.
- `lk agent debugger start` / `say "..."` / `stop`: text conversations that show every tool call.
- `lk agent simulate text --scenarios scenarios.yaml`: full simulated calls judged by an LLM (uses paid inference).

## License

MIT. Based on LiveKit's [agent-starter-python](https://github.com/livekit-examples/agent-starter-python).
