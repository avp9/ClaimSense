# Incident drill: the policy service stops answering

**Goal:** show that a failure raises an alarm, that the operator can find it and recover, and that
the alarm clears. Synthetic data only.

## Before you start
1. Start the system: `./start_all.sh` (or `./up.sh` for containers).
2. Sign in as the auditor and open **Operations**. All services are **Up** and there are no alarms.

## Break it
Pause the policy service, without stopping it (`start_all.sh` stops everything if one service exits).

- Local: `kill -STOP $(lsof -t -iTCP:8003 -sTCP:LISTEN)`
- Containers: `docker pause claimsense-policy-1`

## Detect
Within about 40 seconds the Operations page shows **Policy down**, and the gateway's output has an
`alarm_raised` line. Opening a claim now fails, after about 10 seconds, with "Could not get a response
from the policy service".

## Diagnose
The page names the service. In the gateway's output, take the `request_id` of a failed request
(status 503) and search the other services' output for the same ID. A paused service writes its line
only after it resumes, so the missing line is itself the clue.

## Recover
- Local: `kill -CONT $(lsof -t -iTCP:8003 -sTCP:LISTEN)`
- Containers: `docker unpause claimsense-policy-1`

## Confirm
Within 30 seconds the service is **Up**, the alarm moves to the history with a cleared time, and a
claim opens again. If enough requests failed to raise an **Errors** alarm too, it clears once they
are more than five minutes old.

## Record
| Field | Value |
|---|---|
| Date and operator | |
| Paused at / alarm raised at / cleared at | |
| What the operator saw | |
| Anything in these steps that was unclear | |

Local steps were last run on 2026-12-29: raised 8 s after the pause, cleared 6 s after the resume. The
container commands have not been run.

## What the alarms do not cover
- If the gateway itself stops, nothing raises an alarm. An outside health check is needed (CloudWatch
  after deployment).
- Alarms are shown and logged. They do not send email or messages.
