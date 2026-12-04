# Security model

Run reviewed providers and configurations under a trusted OS account. A provider inherits that account’s filesystem and network access. Keep publication credentials away from untrusted pull requests.

| Boundary | What Distroplane checks | What you control |
| --- | --- | --- |
| Plan | Artifact digest and size, provider identity and executable digest | Protect the reviewed plan and configuration. Plan IDs are content hashes. |
| Provider process | Scoped environment, credential-name collisions, time and payload limits | Trust the executable to handle its own credentials. |
| Recovery and evidence | Durable dispatch records, journal checksums and an exclusive writer | Protect the state directory and trust the origin of restored bundles. A local writer can replace history. |
| Action installer | HTTPS downloads and checksums from the selected release | The `binary` input runs the executable you supply. [Verify release provenance](release-verification.md#manual-archive-installation). |

## Credentials

Store credentials in environment variables and put only their reference names in configuration. Plans persist configuration and provider payloads. The host redacts exact resolved secret values from handled output. Each provider still has to keep secrets out of its diagnostics and results. For GitHub-hosted npm publication, use the [trusted-publishing example](github-actions.md#npm-trusted-publishing).

Provider responses and exported evidence are recorded observations, not independently attested publication proofs. For example, SDKMAN can report API acceptance while WinGet waits for matching manifests in the destination repository. [Provider guides](configuration.md) · [Private vulnerability reporting](../SECURITY.md).
