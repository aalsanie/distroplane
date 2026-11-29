# npm provider

Publishes an existing gzip tarball to an npm-compatible registry through its HTTP API. It does not run `npm publish`, build artifacts, or read `.npmrc`.

## Configuration

Run `distroplane init --destination npm` with a prebuilt package tarball. The package name and version are read from the archive during planning.

```json
{
  "artifact": "package",
  "packagePath": "/absolute/path/to/package.tgz",
  "registry": "https://registry.npmjs.org/",
  "authentication": {"mode": "token", "credential": "npm-publish"}
}
```

| Field | Requirement |
| --- | --- |
| `artifact` | Named artifact in the release configuration |
| `packagePath` | Absolute path to the same bytes; contains `package/package.json` with valid name/version; not private |
| `tag` | Defaults to `latest`; choose a prerelease tag explicitly |
| `access` | Optional `public` or `restricted` |
| `registry` | HTTPS; `allowInsecureHTTP` is only for local tests |

## Authentication

With `mode: "token"`, map the credential reference to an environment variable at apply/reconcile time:

```sh
distroplane apply --config distroplane.json --plan PLAN.json --journal run.journal --credential npm-publish=NPM_TOKEN
```

For OIDC, set `authentication.mode` to `trusted-publishing`. The provider exchanges a supplied ID token through the [npm API](https://api-docs.npmjs.com/); it does not acquire the ID token. Configure direct-publish permission and version lookup access. See the [GitHub Action example](../../docs/github-actions.md#npm-trusted-publishing). Each reconciliation needs a fresh token.

## Publication and recovery

| Condition | Result |
| --- | --- |
| Registry/package/version already has matching SHA-512 integrity and SHA-1 shasum | `PUBLISHED`; no upload |
| Same coordinate, different content | `REJECTED` |
| HTTP 200/201 with affirmative publish acknowledgement | `PUBLISHED` |
| Lost or malformed acknowledgement, timeout, or unconfirmed conflict | Reconcile the original archive; never retry the upload on uncertainty |
| Version absent on reconciliation | `WAITING_EXTERNAL` |

Direct publication and OIDC exchange are exercised against controlled HTTP services. Live registry acceptance must be verified for your trusted publisher configuration. Stage-only publishing, provenance attestations, and changing dist-tags on existing versions are unsupported. Preserve the original tarball and use fresh credentials for recovery.
