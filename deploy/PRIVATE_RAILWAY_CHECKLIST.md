# PluteViral — private Railway renderer acceptance checklist

This is an **internal backend setup**, not a public AI video SaaS launch.
Do not give the raw MoneyPrinterTurbo master key to Android testers.

## Code/configuration
- Railway builds this repository's root `Dockerfile` (not the upstream GHCR image).
- Startup command: `sh deploy/railway-entrypoint.sh`.
- `PLUTEVIRAL_MPT_CONFIG_B64` is a Railway secret containing base64-encoded, valid `config.toml`:
  - `listen_host = "0.0.0.0"`, `listen_port = 8080`;
  - `[app] api_key` is a unique randomly generated key of at least 32 characters;
  - no secret or local `config.toml` is committed to Git.
- `CORS_ALLOWED_ORIGINS` is empty (native-only) or lists exact trusted HTTPS origins; never `*`.
- `PLUTEVIRAL_RENDERING_ENABLED=false` initially; missing or other values also keep video jobs disabled.
- `PLUTEVIRAL_AI_REQUESTS_ENABLED=false` initially; script, search-term and social-metadata generation are disabled until an explicit operator opt-in.
- Settings have to be configured in Railway's secret-variable UI. Do not paste them in chats, screenshots, logs or GitHub issues.

## Startup validation
- Missing, malformed or weak private config prevents server startup.
- A healthy `GET /ping` is **not** proof that rendering works.
- Before connecting any client, check `/api/v1/tasks?page_size=1` with **and without** an API key: unauthenticated access must be rejected.
- An authenticated `POST /api/v1/videos` with `PLUTEVIRAL_RENDERING_ENABLED=false` returns 503 and **does not queue a job**.
- An authenticated `POST /api/v1/scripts` with `PLUTEVIRAL_AI_REQUESTS_ENABLED=false` returns 503 and **does not call the AI provider**.
- **Never** test an actual render until owner confirms provider billing, quota/budget, storage and rights to use assets.

## Security / cost
- Railway may incur infrastructure costs even when video rendering is disabled.
- Do not expose this service as an unrestricted multi-user endpoint: the upstream master key authenticates every user equally.
- No individual user accounts, rate limits, ownership or billing enforcement exist in this backend.
- Use an authenticated server-side broker with per-user authorization, quotas, scoped downloads and provider spending limits before broader tester access.
- Privately check TLS, access restrictions, logs, provider credential billing and storage persistence.
- Provider and media assets must be legal for the intended use; verify external service terms.

## Version and migration note
Railway has announced that older `railway.json` Config as Code is deprecated and will cease to be accepted in early 2027. For an existing service, verify actual configuration source in the Railway dashboard. Migrate to Railway Infrastructure as Code before its hard cutoff or configure deployment settings directly in the dashboard.

## Release gates
1. GitHub Python/Windows/Android tests all green.
2. Build and deploy the owned Docker image privately; no rollout without explicit owner approval.
3. Test authentication, fail-closed video job gate, HTTPS and error handling on a private deployment.
4. Explicit owner approval to configure legitimate LLM/media provider credentials and a small spend cap.
5. One owner-controlled demonstration video, verifying exported playable MP4 and cost.
6. Only then consider a separate secure tester broker and native app connection.
