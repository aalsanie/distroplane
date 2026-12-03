# SDKMAN provider

Registers a previously hosted release archive with SDKMAN. The provider does not upload the archive, announce versions, or change default tags. The **State API** is the default for new vendor accounts; explicit legacy mode supports existing Consumer-Key/Consumer-Token integrations.

## State API

Run `distroplane init --destination sdkman`; enter your existing candidate, version and public download URL. The corresponding script options are `sdkman.candidate`, `sdkman.version` and `sdkman.url` via `--set`.

```json
{
  "artifact": "archive",
  "candidate": "acme",
  "version": "1.2.3",
  "url": "https://example.com/releases/acme-1.2.3.zip",
  "platform": "UNIVERSAL",
  "authentication": {
    "mode": "state",
    "emailCredential": "sdkman-vendor-email",
    "passwordCredential": "sdkman-vendor-password"
  }
}
```

Host identical artifact bytes at `url` before applying. Registration sends candidate, version, platform, URL and SHA-256. Optional fields: `stateDistribution`, MD5 and SHA-512 checksums. Use `UNIVERSAL` for non-Java candidates; direct publication to `java` is unsupported. Legacy platform spellings are normalized.

Supply vendor credentials by environment-variable name:

```sh
distroplane publish --credential sdkman-vendor-email=SDKMAN_VENDOR_EMAIL --credential sdkman-vendor-password=SDKMAN_VENDOR_PASSWORD
```

The provider logs in at `https://state.sdkman.io` and uses a short-lived JWT for one invocation. `stateApi` overrides the endpoint; secrets are never persisted.

## Legacy vendor API

Existing accounts can use:

```json
{
  "mode": "legacy",
  "consumerKeyCredential": "sdkman-consumer-key",
  "consumerTokenCredential": "sdkman-consumer-token"
}
```

Place this object in `authentication`, then map both references with `--credential REF=ENV`. The default endpoint is `https://vendors.sdkman.io/release`; `api` overrides its base. References without `mode` also select legacy behavior. New integrations should use the State API.

## Publication and recovery

| Condition | Result |
| --- | --- |
| State API: matching candidate/version/platform/distribution, URL and exposed checksum | `PUBLISHED`; no registration |
| State API: HTTP 204; legacy API: successful registration response | `PUBLISHED` with vendor-acceptance evidence, not public-index proof |
| Conflicting observed URL, checksum or distribution | `REJECTED` |
| Lost response or unconfirmed conflict | Reconcile; never repeat an uncertain registration |
| Version absent on reconciliation | `WAITING_EXTERNAL` |
| State metadata omits SHA-256 | URL-only evidence, explicitly marked weaker |

Both modes have controlled API tests. The State API can update an existing version; preflight observation cannot prevent concurrent external writers. Coordinate release ownership. Legacy vendor-specific observations require `stateDistribution` to distinguish distributions.

HTTPS is required unless `allowInsecureHTTP` is enabled for private/local testing. See SDKMAN's [Vendor API Integration Guide](https://github.com/sdkman/sdkman-state/wiki/Vendor-API-Integration-Guide), [API Reference](https://github.com/sdkman/sdkman-state/wiki/API-Reference), and [migration notes](https://github.com/sdkman/sdkman-state/wiki/Migrating-from-the-old-Vendor-API).
