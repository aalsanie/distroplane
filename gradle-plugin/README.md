# Distroplane Gradle plugin

Run Distroplane from Gradle 8.14.6 or 9.8.2 with Java 17+. Apply the plugin to the root project. Publication tasks are never attached to the build lifecycle.

Use the [setup example in the README](../README.md#gradle-plugin).

## Usage

Build artifacts, then check and review:

```sh
gradle distroplaneDoctor
gradle distroplanePlan
```

Approve the exact plan ID in your configuration, then run `gradle distroplanePublish`:

```groovy
distroplane {
    confirmPlan = 'sha256-REVIEWED_PLAN_HASH'
}
```

`approve = true` instead authorizes the current plan without a preselected ID.

```sh
gradle distroplaneStatus
gradle distroplaneResume
```

Pending releases fail with CLI exit code 4. Use `run` or `release` to select the original run; `reconcileOnly = true` observes without dispatch. See [recovery](../docs/cli.md#check-and-resume).

`distroplaneValidate` checks configuration. `distroplaneInit` requires `initDestination`, `initRelease` and required nonsecret `initFields`.

## CLI installation

The plugin verifies the release archive, package metadata and executable hashes before caching the CLI and providers in Gradle User Home under `distroplane/cli/<version>/<os>-<arch>/sha256-<digest>/`. Cached files are verified on every invocation; corruption fails closed. Gradle `--offline` requires an existing verified cache.

Set `archiveSha256` to an independently obtained archive digest to pin the download. Release-hosted checksums alone do not authenticate the publisher.

## Multi-project builds

Map declared Distroplane artifact names to exact, already built archive tasks:

```groovy
distroplane {
    artifactTasks.put('app', ':server:jar')
    artifactTasks.put('sources', ':client:sourcesJar')
}
```

The plugin writes a rebased configuration to `.distroplane-gradle/distroplane.json` without modifying the original or running build tasks. Preserve this directory and the release state for recovery. Gradle configuration cache is unsupported because artifact selection reads the live task graph.

## Credentials

```groovy
distroplane {
    credentialMappings.put('npm-publish', 'NPM_TOKEN')
}
```

Only mapped credentials are passed to the CLI. Output containing their values is suppressed.
