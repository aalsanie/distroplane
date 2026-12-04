# Contributing to Distroplane

Keep the core provider-neutral, package-specific behavior in separate provider executables, and the Go module free of external dependencies unless an architecture decision explicitly changes that constraint. See [architecture](docs/architecture.md).

## Checks

Use Go 1.27.3 and run:

```sh
./scripts/check-dependencies.sh
./scripts/check-architecture.sh
./scripts/check-coverage.sh
go vet ./...
go test -race ./...
```

CI also checks formatting, fuzzing, crash recovery, native installers, release builds, and GitHub Action recovery. Linux statement, line and branch coverage gates are mandatory; Windows recovery is tested separately. The benchmark job uploads `performance-evidence` with timings, allocations, peak heap/goroutines, binary sizes and same-runner replay comparisons. Timing comparisons are advisory, not service-level guarantees.

### Java adapters

Build the shared native fixture from the repository root. Use a `.exe` suffix on Windows.

```sh
mkdir -p dist
export DISTROPLANE_FIXTURE_BINARY="$PWD/dist/adapter-fixture"
export DISTROPLANE_UNAPPROVED_CANARY=unapproved-fixture-value
go build -o "$DISTROPLANE_FIXTURE_BINARY" ./maven-plugin/it/fixture-cli/main.go
mvn -f maven-plugin/pom.xml verify
gradle -p gradle-plugin check
```

## DCO

Sign off each commit under the [Developer Certificate of Origin 1.1](https://developercertificate.org/):

```sh
git commit -s
```

## Architecture changes

Changes to provider isolation, dependency policy, persistence formats, protocol boundaries, or recovery/security invariants require corresponding tests and documentation. Update the canonical guide for the affected behavior: [CLI](docs/cli.md), [configuration](docs/configuration.md), [architecture](docs/architecture.md), [security](docs/security-model.md), or the destination-specific provider README. Do not duplicate implementation contracts across pages.

## Release maintenance

Freeze the intended main revision. Require a successful main push CI and **Full release candidate matrix** at that SHA (dispatch full CI if the push skipped it). Rehearse before tagging:

```sh
gh workflow run ci.yml --ref main
gh workflow run release.yml --ref main -f confirmation=REHEARSE
```

Approve the configured environments. Require all applicable jobs to pass, including six native platforms, both MSI architectures, artifact provenance and both staged Java consumers. Retain the staged assets and provenance/consumer reports before expiry. The rehearsal publishes no release.

Push an annotated `vX.Y.Z` tag at the qualified revision. The release workflow verifies and publishes the exact inventory, checks the public release and opens a Homebrew formula PR. Review its checksums and lifecycle CI before merging. See [Windows signing policy](docs/windows-installer.md#signing).

Publish the Java plugins only after the native CLI is public. Create annotated `maven-plugin/vX.Y.Z` and `gradle-plugin/vX.Y.Z` tags at the qualified revision. Dispatch the respective workflow from main:

| Workflow | Confirmation | Environment |
| --- | --- | --- |
| [Maven staging](.github/workflows/maven-central-stage.yml) | `STAGE` | `maven-central` |
| [Gradle publication](.github/workflows/gradle-plugin-publish.yml) | `PUBLISH` | `gradle-plugin` |

Maven requires namespace ownership, Central token and GPG secrets; approve promotion separately in Central Portal. Gradle requires Plugin Portal credentials and may require portal review. Once each plugin is public, run the [clean consumer workflow](.github/workflows/maven-central-consumer.yml) with its published version and adapter (`maven` or `gradle`); require Linux, macOS and Windows success.

WinGet catalog submission is separate from installer publication. Generate manifests with [the MSI manifest generator](scripts/generate-winget-manifests.py), validate and install on Windows, then obtain Microsoft review and verify client availability.
