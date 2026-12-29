<div align="center">

[![CI](https://github.com/Tyro-sc/documentation/actions/workflows/ci.yml/badge.svg)](https://github.com/Tyro-sc/documentation/actions/workflows/ci.yml)
[![Java 17+](https://img.shields.io/badge/Java-17%2B-blue.svg)](https://adoptium.net/)
[![Asciidoctor Maven Plugin](https://img.shields.io/badge/Asciidoctor%20Maven%20Plugin-3.2.0-E40046.svg)](https://docs.asciidoctor.org/maven-tools/latest/)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-green.svg)](./LICENSE)

# Tyro Documentation

**Official reference documentation for [Tyro](https://github.com/Tyro-sc/tyro), published at [doc.tyro.sc](https://doc.tyro.sc).**

[Read the Docs](https://doc.tyro.sc) · [Tyro Repository](https://github.com/Tyro-sc/tyro) · [Starter Templates](https://github.com/Tyro-sc/tyro-starters)

</div>

---

## Purpose

This repository holds the AsciiDoc sources and **executable Groovy test snippets** that power the [Tyro reference documentation](https://doc.tyro.sc).

Tagged Groovy code snippets under `src/test/groovy/sc/tyro/doc/` included in the guide are backed by JUnit 6 tests executed against embedded Javalin pages with Selenium and WebDriverManager, helping keep tested examples accurate as Tyro evolves.

---

## Repository Structure

```text
documentation/
├── pom.xml
├── mvnw / mvnw.cmd
├── CNAME                                    # Custom domain for GitHub Pages (doc.tyro.sc)
└── src/
    ├── docs/asciidoc/
    │   ├── index.adoc                       # Entry point assembling all chapters
    │   ├── overview.adoc                    # DSL User Guide
    │   ├── get_started.adoc
    │   ├── finding_components.adoc
    │   ├── interacting_with_components.adoc
    │   ├── assertions_and_matchers.adoc
    │   ├── extending_tyro.adoc              # Extending Tyro (bundles, components, matchers)
    │   ├── domain_components.adoc           # Reference & FAQ
    │   ├── html5-core.adoc
    │   ├── faq.adoc
    │   └── components/                      # Per-component reference chapters
    └── test/groovy/sc/tyro/doc/             # Executable Groovy code snippets included in docs
```

The AsciiDoc sources under `src/docs/asciidoc/` are organized around three perspectives:

1. **DSL User Guide** (`overview.adoc`, `get_started.adoc`, `finding_components.adoc`, `interacting_with_components.adoc`, `assertions_and_matchers.adoc`) — for test authors writing functional and specification tests.
2. **Extending Tyro** (`extending_tyro.adoc`) — for bundle, design-system, custom component, and custom matcher authors.
3. **Reference & FAQ** (`domain_components.adoc`, `components/*.adoc`, `html5-core.adoc`, `faq.adoc`).

---

## Prerequisites

- **JDK 17 or higher** (`java -version`)
- **Google Chrome** (default) or **Mozilla Firefox** installed locally — *or* **Docker** with `CI=true` — when running the executable documentation snippet tests
- **Python 3** (optional, for running the GitHub Pages assembly unit tests)
- **No local Maven installation required:** the Maven Wrapper (`./mvnw` / `mvnw.cmd`) is included

---

## Building & Testing

### Generate HTML Documentation

Build the rendered HTML site without running browser tests:

```bash
./mvnw clean package -DskipTests
```

The generated HTML output is written to `target/generated-docs/index.html`.

### Run Documentation Snippet Tests

Execute the Groovy documentation snippet tests against a real browser (uses locally installed Chrome by default; pass `-Dbrowser=firefox` for Firefox, or set `CI=true` to run the browser inside Docker via WebDriverManager):

```bash
# Run locally with Chrome (default)
./mvnw test

# Run locally with Firefox
./mvnw test -Dbrowser=firefox

# Run inside Docker (requires Docker)
CI=true ./mvnw test
```

### Run Pages Workflow Tests

Verify the GitHub Pages assembly scripts used during deployment:

```bash
python3 -m unittest discover -s .github/actions -p 'test_pages.py'
```

> **Windows users:** Use `mvnw.cmd` instead of `./mvnw`.

---

## Releasing & Publishing

| Workflow | Trigger | Purpose |
| :--- | :--- | :--- |
| [`.github/workflows/ci.yml`](./.github/workflows/ci.yml) | Pull requests to `main` | Runs Pages script unit tests and `./mvnw test`. |
| [`.github/workflows/release-please.yml`](./.github/workflows/release-please.yml) | Push to `main` | Manages semantic versioning, changelog updates, and GitHub Releases via **Release Please**. |
| [`.github/workflows/release-documentation.yml`](./.github/workflows/release-documentation.yml) | Published GitHub Release or manual dispatch (`tag` input) | Builds the documentation for the release tag and attaches `documentation.tar.gz` to the release. |
| [`.github/workflows/deploy-pages.yml`](./.github/workflows/deploy-pages.yml) | Manual dispatch (`since_version` input) | Assembles versioned documentation from published releases and deploys to GitHub Pages (`doc.tyro.sc`). |

### Release & Deployment Rules

- **Releasing documentation:** Publishing a non-draft, non-prerelease GitHub Release — or manually triggering **Release documentation** with a `tag` input — builds the docs for that tag and attaches `documentation.tar.gz`. The tag (with optional leading `v`) must match the Maven project version, snapshot tags are rejected, and reruns leave existing assets unchanged.
- **Deploying GitHub Pages:** Manually trigger **Deploy GitHub Pages** and provide `since_version` (for example, `1.4.0` or `v1.4.0`). It assembles documentation from published, non-prerelease releases from `since_version` through the latest release (`current` points to the latest release). Any included release missing `documentation.tar.gz` fails the deployment. Snapshot documentation is not published.

---

## Resources & License

- **Live Documentation:** [https://doc.tyro.sc](https://doc.tyro.sc)
- **Tyro Core & Web:** [https://github.com/Tyro-sc/tyro](https://github.com/Tyro-sc/tyro)
- **Starter Templates:** [https://github.com/Tyro-sc/tyro-starters](https://github.com/Tyro-sc/tyro-starters)

Licensed under the [Apache License 2.0](./LICENSE).
