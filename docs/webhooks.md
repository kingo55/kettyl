# Webhooks

kettyl can POST timer events to one or more URLs. Add a `[webhook:<name>]` section per endpoint to your [configuration file](configuration.md). Set `url` to an HTTP or HTTPS URL. Omit `events` to receive all events, or list the ones you want:

```ini
[webhook:home-assistant]
url = https://example.org/api/webhook/<id>
events = started, paused, resumed, completed, cancelled
```

Treat webhook URLs as secrets: they often contain an access ID. Restrict access to the file with `chmod 600 ~/.config/kettyl/config.ini` (adjust the path if you use `XDG_CONFIG_HOME`). Session labels are sent too, so choose endpoints you trust with them.

## Events

| Event | Sent when |
| --- | --- |
| `started` | The timer starts. |
| `paused` / `resumed` | The timer is paused or resumed. |
| `extended` | Time is added from the kettle menu or with `kettyl extend`. |
| `restarted` | The timer is restarted at its original duration. |
| `renamed` | The session name or timer color is edited. |
| `completed` | Time is up. |
| `cancelled` | The session ends early, for example via **End Session**, `kettyl stop` or Ctrl-C. |

## Request body

Each request is a JSON object sent with `Content-Type: application/json` and `User-Agent: kettyl`.

| Field | Value |
| --- | --- |
| `event` | One of the events above. |
| `state` | `running`, `paused`, `completed` or `cancelled`, after the event. |
| `name` | The session label with surrounding whitespace trimmed, or `null`. |
| `color` | `blue`, `green`, `orange`, `purple`, `pink` or `teal`. Random per session; only editable from the macOS menu, where a change sends `renamed`. |
| `planned_seconds` | Original duration in seconds. |
| `elapsed_seconds` | Active seconds so far; pauses and waiting at **Done** don’t count. |
| `remaining_seconds` | Seconds left; `0` once completed. |
| `started_at` | UTC start time, ISO 8601. |
| `ends_at` | Projected UTC finish time while running, otherwise `null`. |
| `heads_up_seconds` | The configured warning time, or `null` when disabled. A receiver can act at `ends_at` minus this value to match the heads-up click. |

Delivery runs in the background. Requests time out after 5 seconds and aren’t retried. If delivery fails, kettyl prints one warning per webhook per session (naming the section, never the URL) and keeps sending later events. Quitting waits up to 5 seconds for pending events, so a slow endpoint can miss the final event.

## Home Assistant

Create a Webhook trigger and use `https://<host>/api/webhook/<webhook_id>` as the URL. A trigger-based template sensor can show the timer state:

```yaml
template:
  - trigger:
      - trigger: webhook
        webhook_id: <webhook_id>
        local_only: false
    sensor:
      - name: Focus timer
        state: "{{ trigger.json.state }}"
        attributes:
          name: "{{ trigger.json.name }}"
          ends_at: "{{ trigger.json.ends_at }}"
```

Home Assistant answers `200` even for an unknown webhook ID. Check that the sensor updates in Home Assistant to confirm the ID is correct.
