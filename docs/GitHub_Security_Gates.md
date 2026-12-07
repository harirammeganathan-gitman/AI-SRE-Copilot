# GitHub Pull Request Security Gates

The repository includes GitHub Actions workflows for tests, secret scanning,
and dependency review. These workflows run on pull requests targeting `main`;
CI and secret scanning also run after pushes to `main`. Dependabot checks
Python dependencies and GitHub Actions weekly.

## Enable repository protections

Some protections are GitHub repository settings and cannot be enabled by
committing workflow files.

1. In **Settings → Code security and analysis**, enable secret scanning and
   push protection where available. Push protection can block supported
   credentials before they enter the repository.
2. In **Settings → Rules → Rulesets**, create a ruleset targeting the `main`
   branch. Require pull requests and require these status checks:
   - `Python checks`
   - `Secret scan`
   - `Dependency review`
3. Also require resolved review conversations and block force pushes and
   branch deletion. Require an approval if another maintainer is available;
   a single-maintainer repository may omit that requirement to avoid blocking
   its own merges.
4. Enable Dependabot alerts and security updates in **Settings → Code security
   and analysis**.

Create the ruleset after the workflows have run once so their status-check
names are available for selection. GitHub's availability of secret scanning,
push protection, and dependency review depends on repository visibility and
the account's GitHub plan.

## What the workflows check

- **CI** installs the project and development dependencies, runs Ruff, and
  runs the test suite on Python 3.14, matching the Render runtime.
- **Secret scan** uses Gitleaks to scan the checked-out Git history, including
  changes in pull requests. The scanner image is version-pinned; update the
  version in `security.yml` when adopting a newer Gitleaks release.
- **Dependency review** fails a pull request if it introduces a high- or
  critical-severity vulnerable dependency in runtime or development scope.
- **Dependabot** proposes dependency and Actions updates weekly. Review and
  merge those updates through the same required checks as other pull requests.

No application credentials are needed by these workflows. The secret scanner
runs against the local checkout in the GitHub-hosted runner and does not
upload the repository to an external scanning service.

## If a secret is detected

Treat a detected credential as compromised: revoke or rotate it immediately,
then remove it from the source. Deleting the value in a later commit does not
remove it from Git history. Rewrite history only when necessary and coordinate
that carefully with collaborators. Keep real `.env` files out of commits;
the repository's `.gitignore` already excludes them while allowing the example
environment files.

These checks are a baseline, not a guarantee. Review pull requests, keep
dependencies current, and use GitHub's native push protection in addition to
the workflow scan.
