---
tags:
  - 180E-DAQ
  - versioning
  - workflow
aliases:
  - DAQ releases
  - Release checklist
---

# Versioning and Releases

Back to [[180E DAQ]] · History: [[180E DAQ - Changelog]]

This note covers how to change the code, publish a new version, and find out later which version produced a given data file.

## The pieces

| Piece | What it is | Where it lives |
| --- | --- | --- |
| **Commit** | A saved snapshot of the code | `git commit` |
| **Branch** | A line of work. `master` is what runs in the lab. Each change is made on its own branch and merged by pull request. | git / GitHub |
| **Tag** | A permanent name for one commit, e.g. `v0.2.0`. Tagging a commit is what makes it a release. | `git tag` |
| **Version number** | Read automatically from the latest tag by *setuptools-scm*. You never type it into the code. | `daq180e --version`, window title, every HDF5 file |
| **Package** | `pyproject.toml` describes how to install `daq180e` and what it needs | repo root |
| **Changelog** | A plain-language list of what changed in each version | [[180E DAQ - Changelog]] |
| **File format version** | The version of the HDF5 *layout*, kept separately from the software version | `FILE_FORMAT_VERSION` in `file_handler.py` |

## Version numbers

Versions have three parts, **MAJOR.MINOR.PATCH**:

| Bump | When | Example |
| --- | --- | --- |
| **MAJOR** (1.4.2 → 2.0.0) | Old analysis scripts can no longer read new files, or the way you operate the program changes fundamentally | Renaming datasets, changing units |
| **MINOR** (1.4.2 → 1.5.0) | New features; old files and scripts still work | A Stop button, an encoder-position dataset |
| **PATCH** (1.4.2 → 1.4.3) | Bug fixes only | Fixing the Test Shot crash |

While the major number is **0** (0.x.y), the software is still settling: bump MINOR for anything significant and PATCH for small fixes. Call it **1.0.0** once the HDF5 format and the main workflow are stable, for example after the data-integrity items in [[180E DAQ - Known Issues]] are fixed.

### What version am I running?

`daq180e --version` and the window title show the installed version, followed by the exact git state in brackets:

| Situation | Shown as |
| --- | --- |
| Exactly on tag `v0.2.0`, no edits | `0.2.0 (git v0.2.0)` |
| 3 commits after `v0.2.0` | `0.2.1.dev3+g1a2b3c4 (git v0.2.0-3-g1a2b3c4)` |
| Uncommitted edits | `… (git v0.2.0-dirty)` |
| Installed from a wheel, not a git checkout | `0.2.0` |

With an editable install (`pip install -e .`), the part in brackets is always current. The first part only refreshes when you re-run `pip install -e .`, so do that after tagging.

## Data file provenance

Every HDF5 file written by v0.1.0 or later carries these attributes on its root group:

| Attribute | Example | Meaning |
| --- | --- | --- |
| `file_format_version` | `1.1` | HDF5 layout version, see [[180E DAQ - HDF5 File Format#Format versions]] |
| `software_version` | `0.1.0` | Installed package version |
| `git_commit` | `ecf1230cacf0…` | Exact commit the program was running, or `unknown` for a wheel install |
| `git_describe` | `v0.1.0`, `v0.1.0-2-g1a2b3c4-dirty` | Nearest tag, plus commits since it. `-dirty` means uncommitted edits. |

```python
import h5py
with h5py.File("run.h5") as f:
    print(dict(f.attrs))
```

To see the code that wrote a file, use `git show <git_commit>`, or check it out with `git switch --detach <git_commit>`.

> [!tip] Take real data with clean, tagged code
> If `git_describe` ends in `-dirty`, the commit alone doesn't fully describe the code that ran. For runs that matter, commit first, or better, run a tagged release.

### When to bump the file format version

| Bump | When | Example |
| --- | --- | --- |
| **MAJOR** (1.x → 2.0) | Existing analysis code must change to read new files | Renaming or moving datasets, changing units |
| **MINOR** (1.1 → 1.2) | Something is added or corrected; old readers still work | A new attribute, actually filling the `time` dataset |

For every bump:
1. Change `FILE_FORMAT_VERSION` in `src/daq180e/widgets/experiment_page_widgets/workers/file_handler.py`.
2. Add a **Data format** entry to the changelog.
3. Add a row to the table in [[180E DAQ - HDF5 File Format#Format versions]].

## Everyday workflow

```bash
git switch master
git pull                                   # start from the latest code
git switch -c fix-time-dataset             # one branch per change
# ... edit, run daq180e, test ...
git add -A
git commit -m "Write the time axis into the HDF5 file"
git push -u origin fix-time-dataset
```

1. Open a pull request on GitHub. Its description template has a checklist: hardware test, docs, changelog, file format, new data files committed.
2. In the same pull request, add a line under **Unreleased** in [[180E DAQ - Changelog]].
3. Merge into `master` once it has been tested.

The package is installed in *editable* mode, so code changes take effect the next time you start `daq180e`; no reinstall is needed. Re-run `pip install -e ".[vicp]"` only when:
- `pyproject.toml` changes (for example a new dependency), or
- you want the version number refreshed after tagging.

## Making a release

1. Everything for the release is merged into `master` and tested on the hardware.
2. In [[180E DAQ - Changelog]], rename `## [Unreleased]` to `## [0.2.0] - 2027-01-15` and add a new, empty `## [Unreleased]` above it. Commit and push.
3. Tag the commit and push the tag:
   ```bash
   git switch master && git pull
   git tag -a v0.2.0 -m "v0.2.0: write time axis, add Stop button"
   git push origin v0.2.0
   ```
4. *Optional:* create a GitHub Release from the tag (GitHub → Releases → *Draft a new release*) and paste in the changelog section.
5. Install it on the lab computer (next section).

Pick the number from the **Unreleased** section using the table above. Never move or reuse a tag: if a release turns out to have a bug, fix it and release `v0.2.1`.

## Installing a version on the lab computer

First time:

```bash
git clone https://github.com/mlitton10/180E_DAQ.git
cd 180E_DAQ
python3 -m venv venv
source venv/bin/activate                  # Windows: venv\Scripts\activate
git checkout v0.2.0
pip install -e ".[vicp]"                  # drop [vicp] when using NI-VISA + VICP Passport
daq180e --version
```

Upgrading, or going back to an older version:

```bash
cd 180E_DAQ
source venv/bin/activate
git fetch --tags
git checkout v0.2.0
pip install -e ".[vicp]"                  # refreshes the version and any new dependencies
```

`git checkout v0.2.0` puts git in *detached HEAD* state. That is normal for running a release; just don't make commits there. Run `git switch master` to get back to development.

> [!note] Installing without git
> `pip install build && python -m build` creates `dist/daq180e-0.2.0-py3-none-any.whl`, which can be installed anywhere with `pip install <file>.whl`. Files written by such an install record `git_commit = unknown`, so build wheels only from a clean, tagged checkout.

## Keeping the documentation in step

- The notes in `docs/` are versioned together with the code, so the copy inside tag `v0.2.0` describes v0.2.0. If the vault is symlinked to `docs/`, Obsidian shows whatever is checked out.
- To read an older version's docs without switching: `git show "v0.1.0:docs/180E DAQ - HDF5 File Format.md"`.
- **Rule:** a pull request that changes behaviour also updates the affected note(s) and the changelog.
- **Before a release** you can ask Claude: *"Update the docs and changelog for everything that changed since v0.1.0."* It compares `git diff v0.1.0..master` with the notes.

## Where things live

| File | Purpose |
| --- | --- |
| `pyproject.toml` | Package name, dependencies, the `daq180e` command, version source |
| `src/daq180e/__init__.py` | `daq180e.__version__` |
| `src/daq180e/provenance.py` | Collects the version and git info for files and the window title |
| `src/daq180e/paths.py` | Locations of bundled config, data and stylesheet files |
| `.github/pull_request_template.md` | Pull-request checklist |
| `.gitignore` | Keeps bytecode, venvs, build output and `.h5` data out of git |
| `src/daq180e/devices/edge_code/requirements-pi.txt` | Packages for the Raspberry Pi |

- **Adding a dependency:** list it under `dependencies` in `pyproject.toml`, then `pip install -e .`.
- **Adding a bundled data file:** put it under `src/daq180e/`, add a constant in `paths.py`, and **commit it**. Only git-tracked files are packaged.
