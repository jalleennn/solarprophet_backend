# Documentation Index

This backend is a **proxy/gateway** in front of the internal Ghana Solar Forecast
Inference API (an ML pipeline service). Clients talk to this backend instead of the
internal API directly; the backend forwards every call, adding caching, retry/backoff
resilience, and local request validation on top.

| Doc | Contents |
|---|---|
| [architecture.md](architecture.md) | File structure, request flow, design decisions |
| [api-reference.md](api-reference.md) | Every proxied endpoint: method, params, body, caching |
| [configuration.md](configuration.md) | All environment variables |
| [caching.md](caching.md) | TTL cache strategy, per-endpoint TTLs, key scheme |
| [resilience.md](resilience.md) | Retry/backoff policy, error-to-status-code mapping |
| [testing.md](testing.md) | Test suite, how to run it, what's covered vs. not |
| [known-issues.md](known-issues.md) | Spec/reality drift found during verification, known limitations |
| [solarprophet-alignment.md](solarprophet-alignment.md) | How this proxy lines up with the larger SolarProphet product plan; what's deferred and why |

See the top-level [README.md](../README.md) for run instructions.
