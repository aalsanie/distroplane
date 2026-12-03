# CLI

Build artifacts first. Start with the [interactive quickstart](../README.md#use), or supply every required field in a script:

```sh
distroplane init --destination npm --release v1.2.3 --artifact 'dist/tool 1.2.3.tgz' --non-interactive
distroplane doctor
distroplane publish --dry-run
```

Set `NPM_TOKEN` before `doctor`. For another account, use a [credential mapping](configuration.md).

`publish --dry-run` saves the plan and provider snapshots without publishing. Review the destination, artifact digest and actions, then approve that exact plan:

```sh
distroplane publish --confirm-plan sha256-REVIEWED_PLAN_HASH
```

Replace the placeholder with the displayed plan ID. Interactive `publish` asks you to type its confirmation; EOF or piped input cannot approve. Providers without review fields show a limited preview: inspect their saved payload before approval.

## Prepare another release

Build to a **new artifact path**, then run `distroplane init --update`. The prompts preserve destinations and credentials, show changes, and save a backup before replacing configuration. No publication occurs.

Scripted npm update:

```sh
distroplane init --update --release v1.2.4 --artifact dist/tool-1.2.4.tgz --non-interactive
```

For other destinations, also pass their new version and URL:

```sh
distroplane init --update --non-interactive --release v1.2.4 --artifact sdkman=dist/tool-1.2.4.zip --set sdkman.version=1.2.4 --set sdkman.url=https://example.com/tool-1.2.4.zip
```

Guided updates support schema 2 with one object per official provider. Edit custom providers, arrays, explicit executables/checksums/release-notes URLs, or schema 1 manually. Keep original artifacts; npm compares both tarballs. `--force` replaces configuration and is separate from an update.

## Check and resume

Select the **original run** after interruption or pending publication:

```sh
distroplane runs
distroplane status --run ORIGINAL_RUN_ID
distroplane resume --run ORIGINAL_RUN_ID --reconcile-only
```

| Result | Next action |
| --- | --- |
| Missing credential before dispatch | Restore its approved environment source; `resume --run ORIGINAL_RUN_ID` |
| Pending external review or uncertain dispatch | Reconcile the original run; wait for destination evidence |
| Rejected, failed dependency, corrupt state or unused historical retry grant | Preserve files and investigate; do not create a replacement run |
| Completed with zero operations | No new publication occurred |

Keep `.distroplane/`, original configuration and artifact bytes. Restore them at their original paths; never delete journals to retry. npm reconciliation also needs its recorded `packagePath`. [CI recovery bundles](github-actions.md#pending-releases) preserve the required files between jobs.

Verify the provider bound to an existing plan:

```sh
distroplane doctor --plan PATH_TO_SAVED_PLAN
```

An installation upgrade cannot replace that retained provider. Evidence reports recorded observations; it does not query current public availability.

## Ambiguous publication recovery

New manual retry authorization is disabled: absence at a destination does not prove an earlier request cannot complete. Reconcile the original run. An **unconsumed historical retry grant** requires manual recovery; do not downgrade to bypass the refusal. Already-dispatched historical attempts remain reconcilable.

## Reference

| Command | Purpose |
| --- | --- |
| `validate` | Check configuration |
| `plan` | Save an immutable plan |
| `evidence --plan PATH --journal PATH` | Export recorded evidence |
| `apply` / `reconcile` | Advanced plan/journal execution or observation |

Use `distroplane help` for flags, `--config PATH` for another configuration, and `--release ID` to select an earlier release. Destination settings: [npm](../providers/npm/README.md), [SDKMAN](../providers/sdkman/README.md), [Homebrew](../providers/homebrew/README.md), [WinGet](../providers/winget/README.md).

`doctor --remote` checks HTTPS TCP reachability, not account authorization. Provider discovery defaults to 10 seconds, planning to 60, and omitted operation timeouts to 120 per attempt (including legacy zero-timeout plans). Explicit shorter deadlines apply; bounded process cleanup may extend elapsed time.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Success, including a preview or no-op; inspect the result |
| 1 | Operational error |
| 2 | Invalid options |
| 3 | Invalid input |
| 4 | Pending |
| 5 | Rejected |
| 6 | Failed or cancelled |

[Configuration](configuration.md) · [Compatibility](compatibility.md) · [Security](security-model.md)
