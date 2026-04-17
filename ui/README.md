# Toyota OS UI

Local Mission Control-style UI for Toyota OS.

## Run

From `C:\toyota-os\ui`:

```powershell
python server.py
```

Then open:

```text
http://127.0.0.1:8020/
```

## What It Does

- Reads live Toyota OS data from Postgres through local API endpoints
- Shows Mission Control, Approval Queue, Lead Detail, Daily Command, and Adapters screens
- Lets you preview and send a DriveCentric-style payload into `toyota_new_lead_intake`
- Lets you approve, hold, edit, and replay queue items from the UI
- Builds calendar-ready events from Toyota OS schedule blocks, appointments, and open follow-up tasks
- Exports an `.ics` file and can post a sync-ready payload to a Google Calendar bridge webhook

## Key Files

- `index.html`: UI shell
- `styles.css`: visual system
- `app.js`: frontend state and API wiring
- `server.py`: static server plus JSON API layer
- `drivecentric_sample.json`: sample adapter payload

## Optional Environment Variables

- `TOYOTA_UI_APPROVAL_MODE`: `n8n` by default. Set to `local` only if you intentionally want the UI server to dispatch approvals directly.
- `TOYOTA_UI_APPROVAL_FALLBACK`: `off` by default. Set to `local` only if you want the UI to fall back to direct dispatch when the Session 2 webhook is unavailable.
- `TOYOTA_UI_GOOGLE_REDIRECT_URI`: defaults to `http://127.0.0.1:8020/oauth/google-calendar/callback`

## Google Calendar Setup

1. Create a Google Cloud OAuth client for a web application.
2. Configure the OAuth consent screen in that same Google Cloud project.
3. Enable the Google Calendar API for that project.
4. Add `http://127.0.0.1:8020/oauth/google-calendar/callback` as an authorized redirect URI.
5. Put your values into `C:\toyota-os\.env`:

```text
GOOGLE_CLIENT_ID=your-client-id
GOOGLE_CLIENT_SECRET=your-client-secret
TOYOTA_UI_GOOGLE_REDIRECT_URI=http://127.0.0.1:8020/oauth/google-calendar/callback
```

6. Restart the UI server.
7. Open `http://127.0.0.1:8020/`, go to `Daily Command`, and use `Connect Google`.
8. After connecting, choose the target calendar and use `Sync Google`.

## Resend Email Setup

Put your Resend values into `C:\toyota-os\.env`:

```text
RESEND_API_KEY=your-resend-api-key
RESEND_FROM_EMAIL=sales@yourdomain.com
RESEND_REPLY_TO=jack@yourdomain.com
```

Then restart the UI server and open the `Adapters` screen:

- `Resend Email` shows whether the provider is configured
- `Send test email` sends directly through Resend
- Approved queue items with `message_type = email` will use Resend for actual delivery

## Approval Dispatch

Approvals now default to the canonical Session 2 path:

1. UI marks the queue item `APPROVED`
2. UI triggers `toyota_message_safety_control`
3. Session 2 runs its gates in `n8n`
4. `n8n` calls the internal UI dispatch endpoint for the actual transport step

That keeps `n8n` as the single outbound gatekeeper while still reusing the hardened Python-side dispatch code for SMS/email delivery and queue updates.
