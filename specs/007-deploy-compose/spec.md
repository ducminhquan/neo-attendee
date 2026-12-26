# Feature Specification: Deploy on one machine with Docker Compose

**Feature Branch**: `claude/deploy-compose-host-config`

**Created**: 2026-12-21

**Status**: Implemented

**Input**: User description: "Đưa mấy cái cấu hình host ấy vào trong Docker Compose bản deploy luôn." (Put the host settings into the deploy Docker Compose.) The settings were made by hand on a team machine: ports bound to localhost, a local S3-compatible store for recordings, and a host name reachable from other devices (a Tailscale name) for the web app and recording downloads.

## Context

`dev.docker-compose.yaml` runs the app for one developer: it publishes ports on every
interface, and recordings need an AWS bucket. When the app was run on a shared team machine,
four things had to be added by hand in an untracked override file and in `.env`:

1. Published ports bound to `127.0.0.1`, so the app is not exposed to the LAN by accident.
2. A local S3-compatible store, because there was no AWS account. MinIO's community
   edition is archived and its image is gone from Docker Hub, so SeaweedFS was used.
3. The store's bucket created by hand.
4. A host name that other devices use (a Tailscale name such as `box.<tailnet>.ts.net`): Django has to
   accept it (`ALLOWED_HOSTS`), and recording download links have to use it
   (`AWS_ENDPOINT_URL`), while the bots inside Docker upload to the same URL.

Without these in the repository, every fresh install repeats the manual work, and the
recording upload fails silently (the bot reports `complete`, the recording API returns 500).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Self-host on one machine with recordings (Priority: P1)

An operator clones the repo, fills `.env`, and starts the app with the dev and deploy
Compose files. Recordings are stored on the same machine and their download links work in a
browser on that machine. Nothing listens on the LAN.

**Independent Test**: Start a fresh Compose project with empty volumes; the bucket is
created, a file uploaded by the worker can be downloaded through the URL the recording API
returns, and `ss -ltn` shows the published ports on `127.0.0.1` only.

**Acceptance Scenarios**:

1. **Given** empty volumes and `.env` with S3 keys and a bucket name, **When** the stack starts, **Then** the bucket exists before the app and worker start.
2. **Given** the stack is running, **When** a bot uploads a recording, **Then** the recording API returns a link that downloads it in a browser on the same machine.
3. **Given** default settings, **When** the stack runs, **Then** ports 8000, 8001 and 9000 listen on `127.0.0.1` only.

### User Story 2 - Reach it from other devices by a host name (Priority: P1)

The operator exposes the app on a private network (for example `tailscale serve`) under a
host name, and sets `PUBLIC_HOST` to that name. The web app accepts that host, and recording
download links use it, so other devices on that network can sign in and download recordings.

**Acceptance Scenarios**:

1. **Given** `PUBLIC_HOST=box.example.ts.net` and the app proxied at `http://box.example.ts.net:8000`, **When** a user signs in there, **Then** login succeeds (host allowed, CSRF passes).
2. **Given** the store proxied at `box.example.ts.net:9000`, **When** the recording API is called, **Then** the link starts with `http://box.example.ts.net:9000/` and downloads from another device; the worker still uploads to the same URL from inside Docker.

### User Story 3 - Existing data survives switching to the deploy file (Priority: P2)

An installation that used a hand-made override with a service named `s3` and volume `s3`
switches to the deploy file without losing stored recordings.

### Edge Cases

- `PUBLIC_HOST` unset: links use `s3.localhost`, which browsers on the host machine resolve to `127.0.0.1`; containers reach the store through a network alias of that name.
- The bucket already exists: the init step does nothing and exits 0.
- S3 keys or bucket name missing from `.env`: Compose refuses to start with a message naming the variable.
- Inside the Docker network `PUBLIC_HOST` resolves to the store, so containers must not use it to reach the app (they use service names; `SITE_DOMAIN` is unchanged).

## Requirements *(mandatory)*

- **FR-001**: A Compose file layered on `dev.docker-compose.yaml` MUST bind every published port to `BIND_ADDRESS` (default `127.0.0.1`).
- **FR-002**: It MUST run an S3-compatible store with a persistent volume, authenticated with `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` from `.env`, and create `AWS_RECORDING_STORAGE_BUCKET_NAME` before the app and worker start.
- **FR-003**: It MUST set `ALLOWED_HOSTS` to `localhost` plus `PUBLIC_HOST`, and `AWS_ENDPOINT_URL` to `http://<PUBLIC_HOST or s3.localhost>:<S3_PORT>` for the app, worker and scheduler.
- **FR-004**: The store MUST be reachable inside the Docker network under the same host name as in the links.
- **FR-005**: No host name, key or secret is committed; all come from `.env`.
- **FR-006**: The store image MUST be pinned by version and digest.
- **FR-007**: `dev.docker-compose.yaml` and application code MUST NOT change.

## Success Criteria *(mandatory)*

- **SC-001**: A fresh install needs no manual step for storage beyond filling `.env`.
- **SC-002**: Recording download links open on the host machine, and on other devices when `PUBLIC_HOST` is set and proxied.
- **SC-003**: Switching an existing hand-made setup keeps its stored files.

## Out of scope

- Production hardening (gunicorn, `DEBUG=False`, HTTPS): the deploy file still runs the dev
  settings and is meant for a trusted private network, not the internet.
- Running the Tailscale proxy itself (`tailscale serve`) from Compose; it stays a host command.
- Bundling the speech-to-text server (separate repository).
