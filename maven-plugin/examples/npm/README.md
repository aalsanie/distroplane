# Maven npm example

Run `npm pack` in your tested npm project and copy the archive to `package.tgz` beside this POM. Set your release ID in `distroplane.json` and supply a scoped `NPM_TOKEN`. The POM maps `npm-publish=NPM_TOKEN`.

Follow the [Maven validate, plan, publish and recovery commands](../../README.md#usage).
