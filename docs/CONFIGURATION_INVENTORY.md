# Generated application configuration inventory

Regenerate with `python scripts/configuration_reference.py`. Values below are code defaults, never the running environment. Production settings and `scripts/check_production.py` apply additional release checks. See PRODUCTION_CONFIGURATION.md for secret provisioning, required infrastructure and libpq/control-plane variables.

| Variable | Code default | Declaration | Production |
|---|---|---|---|
| `CORS_ALLOWED_ORIGINS` | `unset` | `base.py` | See release policy |
| `CSRF_TRUSTED_ORIGINS` | `unset` | `base.py` | See release policy |
| `DEFAULT_FROM_EMAIL` | `'no-reply@localhost'` | `base.py` | See release policy |
| `DJANGO_ALLOWED_HOSTS` | `unset` | `production.py` | Required |
| `DJANGO_SECRET_KEY` | `''` | `base.py` | Required |
| `EMAIL_HOST` | `'localhost'` | `base.py` | See release policy |
| `EMAIL_HOST_PASSWORD` | `''` | `base.py` | See release policy |
| `EMAIL_HOST_USER` | `''` | `base.py` | See release policy |
| `EMAIL_PORT` | `587` | `base.py` | See release policy |
| `EMAIL_TIMEOUT` | `5` | `base.py` | See release policy |
| `EMAIL_USE_TLS` | `True` | `base.py` | See release policy |
| `NOCTA_ALERT_BACKUP_SECONDS` | `90000` | `base.py` | See release policy |
| `NOCTA_ALERT_FAILED_JOBS` | `5` | `base.py` | See release policy |
| `NOCTA_ALERT_FREE_BYTES` | `1073741824` | `base.py` | See release policy |
| `NOCTA_ALERT_FREE_PERCENT` | `20` | `base.py` | See release policy |
| `NOCTA_ALERT_MODERATION_CASES` | `100` | `base.py` | See release policy |
| `NOCTA_ALERT_QUEUE_SECONDS` | `300` | `base.py` | See release policy |
| `NOCTA_ALERT_WORKER_SECONDS` | `1200` | `base.py` | See release policy |
| `NOCTA_ALLOWED_CODECS` | `'mp3,aac,flac,vorbis,opus,pcm_s16le,pcm_s24le,pcm_s32le,pcm_f32le,pcm_f64le,pcm_u8'` | `base.py` | See release policy |
| `NOCTA_APPEAL_DAYS` | `30` | `base.py` | See release policy |
| `NOCTA_AUDIO_BITRATE` | `128000` | `base.py` | See release policy |
| `NOCTA_BACKUP_STATUS_FILE` | `''` | `base.py` | See release policy |
| `NOCTA_CHALLENGE_TTL_SECONDS` | `3600` | `base.py` | See release policy |
| `NOCTA_COPYRIGHT_DECLARATIONS` | `'authority,good_faith'` | `base.py` | See release policy |
| `NOCTA_COPYRIGHT_REQUIRED_FIELDS` | `'contact_email,claimant_name,rights_holder,work,description,signature'` | `base.py` | See release policy |
| `NOCTA_DELIVERY` | `'local'` | `base.py` | See release policy |
| `NOCTA_HSTS_INCLUDE_SUBDOMAINS` | `False` | `production.py` | See release policy |
| `NOCTA_HSTS_PRELOAD` | `False` | `production.py` | See release policy |
| `NOCTA_HSTS_SECONDS` | `0` | `production.py` | See release policy |
| `NOCTA_JWT_ACCESS_MINUTES` | `10` | `base.py` | See release policy |
| `NOCTA_JWT_SESSION_DAYS` | `7` | `base.py` | See release policy |
| `NOCTA_JWT_SIGNING_KEY` | `unset` | `base.py` | See release policy |
| `NOCTA_LOG_LEVEL` | `'INFO'` | `base.py` | See release policy |
| `NOCTA_MAX_AUDIO_BYTES` | `104857600` | `base.py` | See release policy |
| `NOCTA_MAX_AUDIO_SECONDS` | `3600` | `base.py` | See release policy |
| `NOCTA_MAX_PENDING_JOBS` | `3` | `base.py` | See release policy |
| `NOCTA_MAX_UPLOADS` | `3` | `base.py` | See release policy |
| `NOCTA_MEDIA_MEMORY` | `536870912` | `base.py` | See release policy |
| `NOCTA_MEDIA_RETENTION` | `86400` | `base.py` | See release policy |
| `NOCTA_MEDIA_ROOT` | `unset` | `base.py` | See release policy |
| `NOCTA_MEDIA_SCRATCH` | `268435456` | `base.py` | See release policy |
| `NOCTA_METRIC_RETENTION_DAYS` | `90` | `base.py` | See release policy |
| `NOCTA_NUM_PROXIES` | `0` | `base.py` | See release policy |
| `NOCTA_PLAYBACK_DAILY_LIMIT` | `200` | `base.py` | See release policy |
| `NOCTA_PLAYBACK_START_LIMIT` | `60` | `base.py` | See release policy |
| `NOCTA_PLAYBACK_TTL` | `60` | `base.py` | See release policy |
| `NOCTA_RATE_ACCOUNT_LOGIN` | `'20/hour'` | `base.py` | See release policy |
| `NOCTA_RATE_ACCOUNT_PROFILE` | `'30/hour'` | `base.py` | See release policy |
| `NOCTA_RATE_ACCOUNT_REFRESH` | `'120/hour'` | `base.py` | See release policy |
| `NOCTA_RATE_ACCOUNT_REGISTER` | `'10/hour'` | `base.py` | See release policy |
| `NOCTA_RATE_ACCOUNT_RESET` | `'5/hour'` | `base.py` | See release policy |
| `NOCTA_RATE_ACCOUNT_SECURITY` | `'60/hour'` | `base.py` | See release policy |
| `NOCTA_RATE_ACCOUNT_VERIFY` | `'5/hour'` | `base.py` | See release policy |
| `NOCTA_RATE_AUTH` | `'20/hour'` | `base.py` | See release policy |
| `NOCTA_RATE_DISCOVERY` | `'120/minute'` | `base.py` | See release policy |
| `NOCTA_RATE_MEDIA` | `'2000/hour'` | `base.py` | See release policy |
| `NOCTA_RATE_MEDIA_RETRY` | `'30/hour'` | `base.py` | See release policy |
| `NOCTA_RATE_MODERATION` | `'30/hour'` | `base.py` | See release policy |
| `NOCTA_RATE_PLAYBACK_EVENT` | `'120/hour'` | `base.py` | See release policy |
| `NOCTA_RATE_PLAYBACK_TICKET` | `'30/hour'` | `base.py` | See release policy |
| `NOCTA_RATE_SOCIAL_COMMENT` | `'60/hour'` | `base.py` | See release policy |
| `NOCTA_RATE_SOCIAL_FOLLOW` | `'60/hour'` | `base.py` | See release policy |
| `NOCTA_RATE_SOCIAL_INTERACTION` | `'120/hour'` | `base.py` | See release policy |
| `NOCTA_RATE_SOCIAL_NOTIFICATION` | `'300/hour'` | `base.py` | See release policy |
| `NOCTA_RATE_SOCIAL_READ` | `'300/hour'` | `base.py` | See release policy |
| `NOCTA_RATE_STAFF_MFA` | `'5/minute'` | `base.py` | See release policy |
| `NOCTA_RATE_UPLOAD` | `'30/hour'` | `base.py` | See release policy |
| `NOCTA_RATE_UPLOAD_COMPLETE` | `'30/hour'` | `base.py` | See release policy |
| `NOCTA_RETRY_BACKOFF` | `5` | `base.py` | See release policy |
| `NOCTA_STAFF_MFA_SECONDS` | `300` | `base.py` | See release policy |
| `NOCTA_STATIC_ROOT` | `unset` | `base.py` | See release policy |
| `NOCTA_TRENDING_DAYS` | `7` | `base.py` | See release policy |
| `NOCTA_TRUSTED_PROXIES` | `unset` | `base.py` | See release policy |
| `NOCTA_TRUST_PROXY` | `unset` | `production.py` | See release policy |
| `NOCTA_UPLOAD_TTL` | `3600` | `base.py` | See release policy |
| `NOCTA_WAVEFORM_PEAKS` | `1000` | `base.py` | See release policy |
| `POSTGRES_CONNECT_TIMEOUT` | `5` | `base.py` | See release policy |
| `POSTGRES_CONN_MAX_AGE` | `60` | `base.py` | See release policy |
| `POSTGRES_DB` | `'nocta'` | `base.py` | Required |
| `POSTGRES_HOST` | `'127.0.0.1'` | `base.py` | Required |
| `POSTGRES_PASSWORD` | `''` | `base.py` | Required |
| `POSTGRES_PORT` | `5432` | `base.py` | See release policy |
| `POSTGRES_SSLMODE` | `'prefer'` | `base.py` | See release policy |
| `POSTGRES_SSLROOTCERT` | `unset` | `base.py` | See release policy |
| `POSTGRES_USER` | `'nocta'` | `base.py` | Required |
