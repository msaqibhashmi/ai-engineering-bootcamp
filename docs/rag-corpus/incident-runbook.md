# Incident response runbook

This runbook is for the engineering on-call team that looks after the online shop.

## Severity levels

- **SEV1:** checkout or login is down for most users. Respond within 5 minutes and page the
  primary on-call engineer immediately.
- **SEV2:** a major feature is degraded or slow. Respond within 30 minutes.
- **SEV3:** a minor problem with a workaround. Handle it by the next business day.

## On-call rotation

The rotation is weekly and the handover happens every Monday at 10:00. If the primary
on-call engineer does not acknowledge a page within 10 minutes, the page escalates
automatically to the secondary on-call engineer, and then to the engineering manager.

## During a SEV1

1. Acknowledge the page and open an incident channel.
2. Post an update on the status page every 30 minutes until it is resolved.
3. If the cause is a recent release, roll back with the command `deploy rollback --to previous`
   before investigating further.
4. Assign one person as incident commander. That person coordinates and does not debug.

## Rate limits

The public API allows 100 requests per minute for each API key, with a burst allowance of
20 extra requests. Clients that exceed it receive an HTTP 429 response with a Retry-After
header. Limits can be raised temporarily for a key with approval from the platform lead.

## Database

If the primary database fails, automatic failover to the replica completes in about 60
seconds. Backups are kept for 35 days. Restoring a backup is a SEV1 action and needs two
engineers to approve.

## After the incident

Write a blameless postmortem within 5 business days. It must list the timeline, the root
cause, what went well and the follow-up actions with owners.
