# Webex

Attendee bots can join Webex meetings in two ways. Choose one with `webex_settings.join_method` when you create a bot:

| | `web_client` | `sdk` |
|---|---|---|
| How it joins | Opens the meeting link in a browser and asks to join under the bot's name, like a person without a Webex account | As a guest of your Webex organization, using Cisco's official [Webex Browser SDK](https://developer.webex.com/messaging/docs/sdks/browser) |
| Setup | None | A Webex Service App that an admin of your Webex organization has authorized |
| Meeting chat | Reads messages to everyone and to the bot, writes to everyone | No |
| When Webex changes its web page | Can stop working until Attendee is updated | Not affected |

If you don't choose, the bot uses `sdk` when the project has an authorized Service App and `web_client` when it doesn't.

```json
{
  "meeting_url": "https://acme.webex.com/acme/j.php?MTID=m0123456789abcdef0123456789abcdef",
  "bot_name": "My Bot",
  "webex_settings": {"join_method": "web_client"}
}
```

## Joining through the browser

The organization that hosts the meeting decides whether guests can join. Depending on its settings, the bot joins right away, waits in the lobby until the host admits it, or is refused. Webex shows it as an unverified participant.

- **Meetings that require sign-in** can't be joined. The bot ends with a "login required" error.
- **CAPTCHA.** Webex can ask guests for a CAPTCHA, mostly in personal rooms. The bot doesn't solve it. It waits until a person does, see [Answering a CAPTCHA](#answering-a-captcha).
- **Webex captions** are usually not available to guests. Set a transcription provider in `transcription_settings` to get a transcript.
- **Per participant audio** comes from the 3 most recent speakers, where the SDK gives 8.
- **Private messages can't be sent.** The bot reads messages sent only to it, but writes only to everyone.
- **Incoming video can't be turned off**, so an audio only bot uses as much CPU as one that records video.
- Attendee only uses what the web page itself loads. It doesn't sign in, and it doesn't use Webex credentials.

### Answering a CAPTCHA

When Webex shows the bot a CAPTCHA, the picture appears on the bot's page in Attendee. Type the characters and click **Send**, and the bot goes on joining. After a wrong answer the next picture appears.

To ask the users of your own application instead, poll the bot while its state is `joining`:

```
GET /api/v1/bots/bot_xxxxxxxxxxx/captcha
```

```json
{
  "captcha": {
    "id": "Captcha_0a1b2c3d-0000-0000-0000-000000000000",
    "image_base64": "iVBORw0KGgo...",
    "previous_answer_was_wrong": false,
    "expires_at": "2026-12-28T03:00:00Z"
  }
}
```

`captcha` is `null` while there is none. Show the picture to a person, and send back what they type with a `POST` to the same address: `{"id": "Captcha_0a1b...", "answer": "..."}`. For a different picture, send `{"id": "Captcha_0a1b...", "new_image": true}`.

If nobody answers before `automatic_leave_settings.waiting_room_timeout_seconds` is over (15 minutes by default), the bot ends with a "blocked by captcha" error.

## Setup for joining with the SDK

Every project that launches Webex bots with the SDK needs a Webex Service App. You need a Webex organization on a paid plan to create a Service App.

### 1. Create a Service App

1. Sign in to the [Webex Developer Portal](https://developer.webex.com) and go to **My Webex Apps**, then **Create a New App**, then **Service App**.
2. Give it a name and description, and select the `guest-issuer:read` and `guest-issuer:write` scopes.
3. Once it is created, note its Client ID, Client Secret and Service App ID, and your Webex Organization ID.

### 2. Have an admin authorize it

A full admin of your Webex organization has to authorize the Service App in [Control Hub](https://admin.webex.com): **Apps**, then **Service Apps**, then select the app, **Authorize** and **Save**.

### 3. Add it to Attendee

1. In Attendee, go to **Settings → Credentials** and find the Webex Service App card.
2. Click **Add Service App** and enter the Client ID, Client Secret, Service App ID and Organization ID.
3. Click **Authorize with Webex**, and sign in to Webex as the user who created the Service App.

The card then shows the Service App as authorized, and you can launch Webex bots. Attendee keeps the Service App's tokens fresh by itself.

If Webex bots ever fail to connect because the authorization expired or was revoked, click **Authorize with Webex** again.

### Launching a bot

Create the bot with the meeting's URL. Currently, two kinds of Webex URL are supported:

| URL | Example |
|---|---|
| Personal room | `https://acme.my.webex.com/meet/jane.doe` |
| Meeting invitation link | `https://acme.my.webex.com/acme.my/j.php?MTID=m0123456789abcdef0123456789abcdef` |

## Additional setup for self-hosting

If you run your own Attendee instance, it needs a Webex Integration to authorize your projects' Service Apps. You set this up once per Attendee instance.

1. In the [Webex Developer Portal](https://developer.webex.com), go to **My Webex Apps**, then **Create a New App**, then **Integration**.
2. Set the redirect URI to `https://<your Attendee domain>/projects/webex-service-app/oauth-callback/` (use `http://` for `localhost`).
3. Select only the `spark:applications_token` scope.
4. Set these environment variables to the Integration's credentials:

| Variable | Value |
|---|---|
| `WEBEX_INTEGRATION_CLIENT_ID` | The Integration's Client ID |
| `WEBEX_INTEGRATION_CLIENT_SECRET` | The Integration's Client Secret |

Also, Attendee refreshes each Service App's tokens weekly from the scheduler (`python manage.py run_scheduler`), so the scheduler needs to be running. A Webex refresh token expires if it goes unused for 90 days.

## Limitations compared to the other bots

The Webex bot is newly released and has a few limitations compared to the other bots.

- **No chat with the SDK.** Webex doesn't give the SDK's guests access to the meeting chat, so the bot can't read or send chat messages. It can when it joins through the browser.
- **No ability to set caption language.** Only the meeting host can set the language of Webex captions, so the bot cannot set the language.
- **Only personal room and invitation links.** Joining by meeting number, and meetings on Webex's government or regional clouds, are not supported.
- **No per participant video streaming.** Recording video works, but `websocket_settings.per_participant_video` is not supported for Webex.
- **Per participant audio for up to 8 recent speakers.** With the SDK, Webex sends the audio of the 8 most recent speakers separately, so per participant audio and transcription stay accurate when people talk over each other. In meetings where more than 8 people take turns, someone who starts talking after a while may have the first second or so of their speech attributed to someone else.
- **Delayed speech events.** Speech start and stop events arrive about a second late, because that is how quickly Webex reports who is speaking.
