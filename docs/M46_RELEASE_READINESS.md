# NOCTA release readiness after M46

The completion gate is one continuous private-staging journey on the adopted
Linux host. M46's scoped verification is recorded separately.

- **SMTP.** Repeat verification and password reset with the approved sender,
  scoped egress and a controlled inbox on the target host.
- **Worker.** Resume the deferred AppArmor milestone on a host that can load
  and enforce both profiles. Attest decoder and worker labels and effective
  resource controls before starting the release worker.
- **Fresh audio.** In that staging deployment, upload valid and invalid audio
  from Studio, observe processing, readiness or rejection, then publish, play,
  seek and edit a playlist with the newly processed track. Verify the resulting
  ready media and playback tickets with two accounts.
- **Operations.** Verify restricted role grants, TLS, encrypted off-host
  restore, real alerts and old/new worker handoff before release.

[Private staging instructions](PRODUCTION_DEPLOYMENT.md#loopback-only-private-staging-drill) ·
[M46 verification](M46_PRODUCT_COMPLETION.md) ·
[Production release checklist](PRODUCTION_RELEASE_CHECKLIST.md)
