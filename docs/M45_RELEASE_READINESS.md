# NOCTA release readiness after M45

The first private release still requires one complete browser journey through the
production-shaped staging stack. M41–M44 are locally closed. M45 adds a path to
run the frontend, API and database together behind loopback HTTPS. See the
[M45 verification record](M45_PRIVATE_STAGING_INGRESS.md) for what ran.

## Next release gate

1. On the adopted private Linux staging host, load and verify both AppArmor
   profiles, then attest decoder and worker labels and effective cgroups.
2. Provision controlled SMTP with the existing egress policy. Receive the actual
   staging account verification and reset messages, then sign in with that
   account. The separate file-based test result does not certify SMTP delivery.
3. Upload fresh valid audio through Studio. Observe the actual job through
   processing and ready, then play and seek through TLS, confirm HTTP 206 and
   verify private stream or ticket authorization. Exercise invalid-audio
   rejection using another disposable upload.
4. Add the processed track to a playlist, move it, remove it and verify state
   after re-navigation. Repeat the private track, playlist and media checks
   with a separate account. Retain the M44.1 stale-order regression.
5. Verify the approved host, trusted TLS, migration and runtime grants, SMTP,
   representative off-host restore, monitoring delivery and worker handoff
   before release. Follow the [production deployment procedure](PRODUCTION_DEPLOYMENT.md)
   and [release checklist](PRODUCTION_RELEASE_CHECKLIST.md).

[Build and start the private staging drill](PRODUCTION_DEPLOYMENT.md#loopback-only-private-staging-drill)
