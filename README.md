# Tyro Documentation

Reference documentation for [Tyro](https://github.com/Tyro-sc/tyro), published at [doc.tyro.sc](https://doc.tyro.sc).

## Structure

The AsciiDoc sources live under `src/docs/asciidoc/` and are organized around two perspectives:

1. **DSL User Guide** (`overview.adoc`, `get_started.adoc`, `finding_components.adoc`, `interacting_with_components.adoc`, `assertions_and_matchers.adoc`) — for test authors writing functional and specification tests.
2. **Extending Tyro** (`extending_tyro.adoc`) — for bundle, design-system, custom component, and custom matcher authors.
3. **Reference & FAQ** (`domain_components.adoc`, `components/*.adoc`, `html5-core.adoc`, `faq.adoc`).

Executable Groovy code snippets included in the docs live under `src/test/groovy/sc/tyro/doc/`.

## Building the documentation

Generate the HTML documentation (without running browser tests):

```bash
./mvnw clean package -DskipTests
```

The rendered HTML is written to `target/generated-docs/index.html`.

## Publishing

Releases are managed by **Release Please** (`.github/workflows/release-please.yml`)
on `main`.

Publishing a non-draft, non-prerelease GitHub Release—or manually triggering the
**Release documentation** workflow (`.github/workflows/release-documentation.yml`)
with a `tag` input—builds the documentation for that tag and attaches
`documentation.tar.gz` to the release. The tag (with optional leading `v`) must
match the Maven project version, snapshot tags are rejected, and reruns leave
existing assets unchanged.

To publish the versioned site to GitHub Pages, manually trigger the
**Deploy GitHub Pages** workflow (`.github/workflows/deploy-pages.yml`) and
provide `since_version` (e.g. `1.4.0` or `v1.4.0`). It assembles documentation
from published, non-prerelease releases from `since_version` through the latest
release (`current` points to the latest release). A missing `documentation.tar.gz`
asset on any included release fails the deployment. Snapshot documentation is not
published.

Run the documentation snippet tests (requires Docker or a local Chrome/Firefox browser):

```bash
./mvnw test
```
