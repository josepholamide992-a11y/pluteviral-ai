# PluteViral 2D Animation Studio — internal beta

## What it is
An original, self-hosted, CPU-only 2D cartoon-animation renderer. Frames are
drawn with Pillow and encoded by FFmpeg as H.264 MP4 (360 × 640 at 12 fps).
It produces a **silent** 9:16 video with a moving cartoon character, scrolling
clouds, background scenery and text scenes. It is not AI character generation
or lip-sync. It does not use any external video provider or paid model.

## Android app v0.4.0
Users can create/edit a draft, click **Make 2D cartoon video**, and then refresh
status or download/share the MP4. The Android app must connect to an approved
HTTPS API endpoint in Settings with an API key. A Railway service with no public
domain is intentionally NOT directly reachable from an arbitrary Android phone.
Do not share the master engine key with public testers. A separate user-aware
HTTPS broker (auth, quotas, ownership, download authorization, rate limits) is
required before public testing of server renders.

## Operations / cost guardrails
- Rendering requires `PLUTEVIRAL_2D_RENDERING_ENABLED=true` set by the operator.
  Default is **off**.
- This flag is independent from `PLUTEVIRAL_RENDERING_ENABLED` and
  `PLUTEVIRAL_AI_REQUESTS_ENABLED`; keep both paid-capable flags **false**.
- Requests are limited to 8–16 seconds, title 120 characters, script 850.
- At most 1 active + 1 waiting job, both in memory. Single replica only.
- Job metadata and results expire one hour after creation (on subsequent lookups).
- Job outputs use a private temporary folder, are not mounted under static routes,
  and use authenticated `/api/v1/animation2d/{id}/download` only.
- All jobs are transient: service restart loses the queue and may erase outputs.
  Production needs persistent storage, per-user isolation and task recovery.
- No public domain / TCP proxy is authorised for the current Railway staging service.
- Railway CPU, memory and build usage can still incur infrastructure charges.
- Video and music rights remain the creator's responsibility.

## Safe deployment process
1. Run Python CI and Android tests for feature branch.
2. Stage a source change to the reviewed feature commit in Railway staging.
3. Explicitly approve and commit staging deployment; never enable provider-based AI.
4. Confirm Railway health, authentication and no public domain.
5. Set `PLUTEVIRAL_2D_RENDERING_ENABLED=true` in staging only when allowed
   for owner-controlled, bounded private render smoke testing.
6. Do not connect the Android APK directly to a raw master-key endpoint for
   untrusted testers.

## API
- POST `/api/v1/animation2d`: `{topic,script,duration_seconds:12}`.
- GET `/api/v1/animation2d/{uuid}`: `{state,progress,videos,error}` envelope.
- GET `/api/v1/animation2d/{uuid}/download`: authenticated H.264 MP4.

All three require the configured `x-api-key` header when authentication is
enabled. The isolated 2D animation service is not affected by the paid-render
gate; it has a separate opt-in flag.
