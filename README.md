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

Pushing a non-SNAPSHOT tag triggers GitHub Actions to build its documentation,
create a GitHub Release if needed, and attach `documentation.tar.gz`. The tag
must match the Maven project version. Existing draft or prerelease releases are
not published automatically, and reruns leave existing assets unchanged.

The versioned site is assembled from assets on published, non-prerelease GitHub
Releases; `current` points to the latest release. A missing asset fails the
deployment. Snapshot documentation is not published.

Run the documentation snippet tests (requires Docker or a local Chrome/Firefox browser):

```bash
./mvnw test
```
