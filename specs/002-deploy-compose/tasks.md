# Tasks: Deploy on one machine with Docker Compose

**Input**: `specs/002-deploy-compose/`
**Tests**: end-to-end verification in plan.md (no application code changes).

- [x] T001 [US1] `deploy.docker-compose.yaml`: bind app, streamer and store ports to `BIND_ADDRESS`
- [x] T002 [US1] Add SeaweedFS `s3` service (pinned digest, volume `s3`, keys from `.env`) and `s3-init` bucket creation; app and worker wait for `s3-init` to complete
- [x] T003 [US2] Set `ALLOWED_HOSTS` and `AWS_ENDPOINT_URL` from `PUBLIC_HOST` (fallback `s3.localhost`); network alias for the store
- [x] T004 [P] Docs: `docs/self-hosting-compose.md`, README pointer, new variables in `docs/environment-variables.md`
- [x] T005 [P] `make deploy-up` / `deploy-down` / `deploy-logs`
- [x] T006 [US1] Verify a fresh install in a separate Compose project
- [x] T007 [US2][US3] Verify the team machine: tailnet sign-in, tailnet download link, worker upload, old files kept
