"""Identify exactly which code is running, so it can be stamped into data files."""
import subprocess
from functools import lru_cache

from daq180e import __version__
from daq180e.paths import PACKAGE_DIR

UNKNOWN = "unknown"


def _git(*args: str) -> str | None:
    """Run a git command in the package directory; None if git or the repo is unavailable."""
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=PACKAGE_DIR,
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip()


@lru_cache(maxsize=1)
def software_provenance() -> dict[str, str]:
    """Version information recorded in every data file.

    software_version  installed package version, e.g. "0.1.0" or "0.1.1.dev3+g1a2b3c4"
    git_commit        full hash of the checked-out commit, or "unknown"
    git_describe      e.g. "v0.1.0", "v0.1.0-3-g1a2b3c4", "v0.1.0-dirty"; "-dirty" means
                      there were uncommitted changes, so the commit alone doesn't describe the code

    With an editable install (pip install -e .) software_version only refreshes when you
    reinstall, so the git fields are the authoritative record. They are "unknown" when
    the package was installed from a wheel rather than run from a git checkout.

    The result is cached, so call this once at start-up to capture the code as loaded.
    """
    # Only trust git if this package's own files are tracked there. That excludes a
    # wheel install that happens to sit in a venv inside the repository.
    in_checkout = _git("ls-files", "--error-unmatch", "__init__.py") is not None

    commit = _git("rev-parse", "HEAD") if in_checkout else None
    describe = _git("describe", "--tags", "--always", "--dirty") if in_checkout else None

    return {
        "software_version": __version__,
        "git_commit": commit or UNKNOWN,
        "git_describe": describe or UNKNOWN,
    }


def version_label() -> str:
    """Short human-readable version for window titles and --version."""
    info = software_provenance()
    if info["git_describe"] == UNKNOWN:
        return info["software_version"]
    return f'{info["software_version"]} (git {info["git_describe"]})'
