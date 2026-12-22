# Operations

## Deployment

Two instances of the API run side by side on the same host behind the gateway, against the same SQLite file. The gateway
sends each request to either of them. Reminders are enabled on one instance only (`Reminders:Enabled`).

## Settings

| Key | Meaning | Default |
| --- | --- | --- |
| `ConnectionStrings:Main` | SQLite connection string | `Data Source=quillfern.db` |
| `Reminders:Enabled` | run the reminder worker in this instance | `true` |
| `Reminders:Interval` | time between two runs | `00:05:00` |
| `Reminders:BatchSize` | reminders handled in one run | `50` |

## Reminders

The worker looks for reminders that are due and whose rental is out, and sends one message for each.

- A customer gets a given reminder once.
- A message which cannot be sent is tried again on the next run, one attempt per run. After 5 failed attempts the
  reminder becomes `Failed` and is left alone. `Attempts` and `LastError` tell support what happened.
- Stopping the service is not a failed attempt.
