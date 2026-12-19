# Data Model

## Credentials (type OPENAI) — encrypted JSON
| Field | Required | Secret | Rules |
|-------|----------|--------|-------|
| `api_key` | yes | yes | non-empty |
| `base_url` | no | no | absolute `http`/`https` URL with host; trailing `/` stripped; must match `OPENAI_BASE_URL_PREFIX_ALLOWLIST` when set; empty = absent |

Effective endpoint: `base_url` → env `OPENAI_BASE_URL` → `https://api.openai.com/v1`, then `+ "/audio/transcriptions"`.

No schema migration; existing rows (`{"api_key"}`) are valid.

## TranscriptionSettings.openai (per bot)
`model`: string, min length 1 (was enum). Other fields unchanged.
