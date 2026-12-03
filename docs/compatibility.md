# Compatibility

The [machine-readable inventory](../protocol/schema/v1/compatibility.json) lists supported formats.

| Interface | Versions | Reader behavior |
| --- | --- | --- |
| Provider protocol | 1 | Accept unknown optional fields; reject unsupported operations, versions and capabilities |
| Configuration | 1 generic; 2 official frontend | Reject unknown envelope/options fields; v1 provider configuration is opaque |
| Saved plan | Read 1/2; write 2 | Verify identity; reject unknown structural fields; never migrate saved plans |
| Journal | 2 | Reject unknown fields, invalid sequence/identity and complete corrupt frames |
| Evidence / CLI JSON | 1 | Accept additive fields; reject unsupported versions and unknown states; inspect exit status |

The inventory's legacy `schemaVersions.config` scalar remains unchanged; use `supportedConfigVersions` for all readers and `supportedPlanVersions` for readable plans. The plan scalar identifies the writer.

Schemas describe structure. Runtime checks also enforce duplicate-key rejection, correlation, payload limits, dependencies, path/URL safety, artifact identity and references. Only a verified incomplete final journal frame may be trimmed for execution; preserve complete corrupt records.

## Consume results

`publish --json` returns a preview or an approved run. A consumer that counts recorded publications can check both the result and the process exit status:

```python
states = {"PLANNED", "READY", "RUNNING", "BLOCKED", "WAITING_EXTERNAL",
          "PUBLISHED", "REJECTED", "FAILED", "CANCELLED"}

def recorded_publications(result, exit_code):
    if exit_code != 0 or result["outputSchemaVersion"] != "1":
        raise ValueError("inspect the release status and diagnostics")
    plan = result["plan"]
    if plan["outputSchemaVersion"] != "1":
        raise ValueError("unsupported plan output")
    if not result["approved"]:
        if "run" in result:
            raise ValueError("unexpected run in a preview")
        return 0  # Preview
    run = result["run"]
    if (run["outputSchemaVersion"] != "1" or plan["planId"] != run["planId"] or
            plan["targets"] != len(run["targets"]) or
            plan["operations"] != len(run["operations"])):
        raise ValueError("inconsistent plan and run")
    for records in (run["targets"], run["operations"]):
        if any(not isinstance(record["state"], str) or record["state"] not in states for record in records):
            raise ValueError("unknown distribution state")
    return sum(op["state"] == "PUBLISHED" for op in run["operations"])
```

A completed run with zero operations is a no-op. Pending, rejected, and failed runs have distinct [exit codes](cli.md#exit-codes).

| States | Meaning |
| --- | --- |
| `PLANNED`, `READY`, `RUNNING` | Local execution progress |
| `BLOCKED` | Pre-dispatch prerequisite failure; never a provider result or retry authorization |
| `WAITING_EXTERNAL`, `PUBLISHED`, `REJECTED` | The only states a provider may return |
| `FAILED`, `CANCELLED` | Local terminal outcomes |

Mixed runs may still need reconciliation despite their aggregate state. `legacyRetryPending` identifies an unsupported historical retry grant; it does not change the exit code.

## Publication review

An optional protocol-1 plan response field describes the provider's actual planned action:

```json
{
  "reviewFields": [
    {"label": "Destination", "value": "https://registry.example.com/"},
    {"label": "Version", "value": "1.2.3"}
  ]
}
```

| Constraint | Limit |
| --- | --- |
| Ordered entries | 0–16 |
| Unique, nonempty label | 80 Unicode code points |
| Nonempty value | 512 Unicode code points |
| Compact JSON | 8192 UTF-8 bytes |

Unknown entry keys, invalid UTF-8, replacement characters, controls, format characters, line/paragraph separators and surrounding whitespace are rejected. Fields must contain no secrets; repository review values cannot embed query/fragment data.

Schema-2 plans hash these fields into their identity. Schema-1 plans retain their original identity and have no review fields. Old protocol clients may ignore the additive wire field; old plan readers cannot read schema 2. Providers without fields show a limited preview.

## Upgrades and recovery

Preserve original configuration, artifacts, plans, journals, catalog and retained providers. The compatibility suite builds tagged v0.9.3 and exercises its saved state. Journal 1 and other pre-1.0 releases are not supported by that claim.

Unsupported or damaged state must be refused without mutation. Do not replan an unfinished release, substitute provider bytes or downgrade past a safety refusal. See [original-run recovery](cli.md#check-and-resume) and [retired retry grants](cli.md#ambiguous-publication-recovery).

## Support policy

Documented 1.x machine interfaces remain compatible throughout 1.x. Non-security deprecations require **two minor releases and 90 days**, whichever is longer; removal requires a major release.

A narrowly reviewed security exception may restrict unsafe behavior when no compatible mitigation exists. Publish affected versions, justification, behavior changes and safe migration/recovery instructions.
