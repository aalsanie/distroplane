# Distroplane

[![CI](https://github.com/aalsanie/distroplane/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/aalsanie/distroplane/actions/workflows/ci.yml) [![CodeQL](https://github.com/aalsanie/distroplane/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/aalsanie/distroplane/actions/workflows/codeql.yml) [![CLI Release](https://img.shields.io/github/v/release/aalsanie/distroplane?label=CLI)](https://github.com/aalsanie/distroplane/releases/latest) [![Maven Central](https://img.shields.io/maven-central/v/io.github.aalsanie/distroplane-maven-plugin?label=Maven%20plugin)](https://central.sonatype.com/artifact/io.github.aalsanie/distroplane-maven-plugin) [![License](https://img.shields.io/github/license/aalsanie/distroplane)](LICENSE)

Publish prebuilt releases to npm, SDKMAN, Homebrew, and WinGet.

These examples target CLI 1.0.0 and Java plugins 1.1.0. For versions available to install today, see [CLI releases](https://github.com/aalsanie/distroplane/releases/latest), [Maven Central](https://central.sonatype.com/artifact/io.github.aalsanie/distroplane-maven-plugin), and the [Gradle Plugin Portal](https://plugins.gradle.org/plugin/io.github.aalsanie.distroplane).

## Install

```sh
brew install aalsanie/tap/distroplane
```

On Windows, download the [x64 or ARM64 MSI installer](https://github.com/aalsanie/distroplane/releases/latest).

[Other installation options](docs/release-verification.md).

## Use

Build your artifact first, then run:

```sh
distroplane init
distroplane doctor
distroplane publish
```

Choose a destination in `init`, set the credential it names, then review the plan in `publish`.

To check or continue an existing release:

```sh
distroplane status
distroplane resume
```

Pending means the destination has yet to confirm publication. Keep `.distroplane/`, the original configuration and the artifact so you can resume the same run.

For the next release, build the new artifact at a different path and run

```sh
distroplane init --update
distroplane doctor
distroplane publish
```

Select earlier runs with `status --release ID` or `resume --release ID`. [CLI usage](docs/cli.md).

## Maven plugin

<details>
<summary>Maven configuration and usage</summary>

Add the [Maven plugin](https://central.sonatype.com/artifact/io.github.aalsanie/distroplane-maven-plugin) to `<build><plugins>` in your `pom.xml`:

```xml
<plugin>
  <groupId>io.github.aalsanie</groupId>
  <artifactId>distroplane-maven-plugin</artifactId>
  <version>1.1.0</version>
  <configuration>
    <cliVersion>1.0.0</cliVersion>
    <config>distroplane.json</config>
  </configuration>
</plugin>
```

With a prebuilt artifact and `distroplane.json`, run `mvn io.github.aalsanie:distroplane-maven-plugin:1.1.0:plan` to review a release. [Maven usage](maven-plugin/README.md).

</details>

## Gradle plugin

<details>
<summary>Gradle configuration and usage</summary>

Apply the [Gradle plugin](https://plugins.gradle.org/plugin/io.github.aalsanie.distroplane) to the root project:

```groovy
plugins {
    id 'io.github.aalsanie.distroplane' version '1.1.0'
}

distroplane {
    cliVersion = '1.0.0'
    config = 'distroplane.json'
}
```

With a prebuilt artifact and `distroplane.json`, run `gradle distroplanePlan`. [Gradle usage](gradle-plugin/README.md).

</details>

## GitHub Action

<details>
<summary>Workflow example</summary>

Publish a prebuilt artifact from a GitHub Actions workflow:

```yaml
- uses: aalsanie/distroplane@58132454dc7b276d7f3d25989686f0db41869836 # reviewed Action source
  env:
    NPM_TOKEN: ${{ secrets.NPM_TOKEN }}
  with:
    version: 1.0.0
    command: publish
    approve: 'true'
    credential-mappings: npm-publish=NPM_TOKEN
```

Requires `distroplane.json` in the checked-out repository and a configured npm destination. [OIDC and recovery](docs/github-actions.md).

</details>

[CLI](docs/cli.md) · [Configuration](docs/configuration.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)

Apache-2.0.
