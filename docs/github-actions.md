# GitHub Action

Publish a prebuilt artifact from a GitHub Actions workflow using the same `distroplane.json` as the CLI.

```yaml
name: Publish
on:
  workflow_dispatch:
permissions:
  contents: read
jobs:
  publish:
    runs-on: ubuntu-latest
    outputs:
      plan: ${{ steps.publish.outputs.plan-id }}
      run: ${{ steps.publish.outputs.run-id }}
      pending: ${{ steps.publish.outputs.pending }}
      recovery: ${{ steps.publish.outputs.recovery-artifact-id }}
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      # Build or download the artifact at the path in distroplane.json here.
      - uses: aalsanie/distroplane@58132454dc7b276d7f3d25989686f0db41869836 # reviewed Action source
        id: publish
        env:
          NPM_TOKEN: ${{ secrets.NPM_TOKEN }}
        with:
          version: 1.0.0
          command: publish
          approve: 'true'
          credential-mappings: npm-publish=NPM_TOKEN
          upload-recovery: 'true'
          recovery-retention-days: '30'
  resume:
    needs: publish
    if: needs.publish.outputs.pending == 'true'
    runs-on: ubuntu-latest
    steps:
      - uses: aalsanie/distroplane@58132454dc7b276d7f3d25989686f0db41869836 # reviewed Action source
        env:
          NPM_TOKEN: ${{ secrets.NPM_TOKEN }}
        with:
          version: 1.0.0
          command: resume
          restore-recovery: 'true'
          recovery-artifact-id: ${{ needs.publish.outputs.recovery }}
          recovery-plan-id: ${{ needs.publish.outputs.plan }}
          run-id: ${{ needs.publish.outputs.run }}
          reconcile-only: 'true'
          credential-mappings: npm-publish=NPM_TOKEN
```

`approve: 'true'` authorizes publication. Pin the Action by commit and the native CLI by version.

## Pending releases

The second job observes the original run with fresh credentials. Required inputs come from the trusted publication job, not a replacement plan:

| Input | Purpose |
| --- | --- |
| `recovery-artifact-id` | Exact uploaded bundle |
| `recovery-plan-id` | Original immutable intent |
| `run-id` | Original execution history |
| `reconcile-only: 'true'` | Observe without dispatching new operations |

Use the same runner OS, architecture and absolute `GITHUB_WORKSPACE`. If missing credentials blocked dispatch, restore their approved source and omit `reconcile-only` to continue.

The schema-2 bundle includes original configuration, catalog, referenced plans/journals, selected artifacts and retained providers. It includes npm's original tarball and an explicitly selected local CLI binary. Custom-provider auxiliary files need separate retention.

Only an **unclaimed** reviewed plan can use `command: publish` with matching `confirm-plan` and `recovery-plan-id`. Existing runs require `command: resume`.

Restore only trusted bundles: checksums verify consistency, not origin. The example requests 30-day retention, subject to repository policy. After expiry, or with an older bundle format, recover from a compatible trusted backup; do not republish because state is missing.

## npm trusted publishing

Register this workflow as the package's trusted publisher with direct-publish permission. Set the destination's `authentication.mode` to `trusted-publishing`. Grant job permissions:

```yaml
permissions:
  contents: read
  id-token: write
```

In the Distroplane step's `with` block, replace `credential-mappings` with:

```yaml
oidc: npm
npm-oidc-ref: npm-publish
```

The Action obtains a fresh token for the official npm HTTPS registry on each invocation. `oidc: required` only checks availability; it does not acquire a token. Plain CLI use requires an externally supplied ID token.

See [all Action inputs and outputs](../action.yml), [CLI usage](cli.md), and [configuration](configuration.md).
