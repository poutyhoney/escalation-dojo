# Escalation Dojo: project guidelines

A voice AI support-call trainer for Twilio ConversationRelay and Claude. See
`BUILD-BRIEF.md` for the architecture and build plan.

## Repo rules

- Public GitHub repo, MIT license. `main` is protected: all work goes
  through a branch and a PR, one PR per milestone (smaller is fine). CI
  must pass before merge.
- Never push directly to `main`, force-push, or change CI/deploy config
  without explicit approval.
- Stop and ask before: adding a dependency not listed in `BUILD-BRIEF.md`,
  changing the database schema outside a migration, spending money (Twilio
  purchases, Cloud Run settings that cost money, paid tiers), or calling
  any real phone number other than the maintainer's own.
- Verify Twilio ConversationRelay, TwiML and Anthropic SDK details against
  current docs before writing code. The build brief's notes are a starting
  point, not a spec.
- All people, companies and data in scenarios are fictional. No real
  customer data, no real company names or logos (the hackathon rules
  forbid third-party trademarks in the demo).

## Writing style and scope for README, BUILD-BRIEF, docs and the Devpost write-up

- These files describe the app only: what it does, how it works, how to
  run it, what it measured. No personal narrative, career framing, or
  resume language, regardless of what comes up in conversation while
  building it.
- No em dashes. Avoid "leverage," "robust," "seamless," "comprehensive,"
  "innovative," "scalable." Short, plain sentences. Numbers must be real
  measurements from this repo, never estimates presented as results.
