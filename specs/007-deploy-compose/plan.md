# Implementation Plan: Deploy on one machine with Docker Compose

**Branch**: `claude/deploy-compose-host-config` | **Date**: 2026-12-21 | **Spec**: [spec.md](spec.md)

## Summary

Add `deploy.docker-compose.yaml`, an override layered on `dev.docker-compose.yaml`. It rebinds
published ports with `!override`, adds a SeaweedFS service `s3` and a one-shot `s3-init` that
creates the bucket, and sets `ALLOWED_HOSTS` and `AWS_ENDPOINT_URL` from `PUBLIC_HOST`. No
Python change: settings already read these variables, and Compose `environment` takes
precedence over `.env` because `load_dotenv()` does not override existing variables.

## Technical Context

**Language/Version**: Docker Compose (v2.24+ for `!override`)
**Primary Dependencies**: `chrislusf/seaweedfs:4.58` (Apache-2.0), pinned by digest
**Storage**: Docker volume `s3`
**Testing**: manual end-to-end on a fresh Compose project (see Verification); no Python code changed, so no new unit test
**Constraints**: FR-005 (no secrets in repo), FR-007 (dev file unchanged)

## Decisions

| Decision | Why | Rejected |
|---|---|---|
| Override file, not a copy of the dev file | One place for service definitions; dev users unaffected | Standalone deploy file (duplication) |
| SeaweedFS | Maintained, Apache-2.0, one container, S3 + presigned URLs | MinIO CE (archived, image removed from Docker Hub); Garage (needs layout setup step) |
| Store name = `PUBLIC_HOST` network alias | The signed URL (host is part of the SigV4 signature) works both for uploads inside Docker and downloads outside | Separate internal/external endpoints (needs code change in storage URL generation) |
| `-ip=s3` for SeaweedFS | Its master advertises this address; `127.0.0.1` made `weed shell` from `s3-init` hang | `-ip=127.0.0.1` |
| `depends_on: service_completed_successfully` on `s3-init` | App and worker never start before the bucket exists | Plain `depends_on` (only waits for start) |
| `s3.localhost` fallback | Browsers and systemd-resolved map `*.localhost` to `127.0.0.1`, so links work with no `PUBLIC_HOST` | `localhost` (inside a container it is the container itself) |

## Constitution Check

| Principle | Status |
|-----------|--------|
| I. Public API compatibility | PASS. No API change. |
| II. Platform isolation | PASS. No adapter touched. |
| III. Tests for risky logic | PASS. No new logic in code; verified end to end on a fresh install. |
| IV. Data and secrets safety | PASS. Keys only in `.env`; existing volume kept (same service and volume name). |
| V. Simplicity first | PASS. One file plus docs, no new code or Python dependency. |
| VI. Conventional history | PASS. `build(deploy): ...`, no version bump (no app change). |

## Verification

1. `docker compose -p deploytest --env-file <copy of .env with APP_PORT=18000, S3_PORT=19000> -f dev.docker-compose.yaml -f deploy.docker-compose.yaml up -d`: `s3-init` prints `created bucket`, exits 0; the worker uploads a file through `S3FileUploader`; the storage URL downloads from the host with 200; only `127.0.0.1:19000` listens.
2. On the team machine with `PUBLIC_HOST` set and `tailscale serve` on 8000/9000: sign-in through the tailnet URL, recording API link on the tailnet host downloads, worker uploads through the same URL, files stored before the switch still download.
