---
tags:
  - 180E-DAQ
  - changelog
aliases:
  - DAQ changelog
---

# Changelog

Back to [[180E DAQ]] · How releases work: [[180E DAQ - Versioning and Releases]]

Notable changes, newest first. Each version uses these headings:
- **Added**, **Changed**, **Removed**, **Fixed**
- **Data format**: anything that changes what is written to HDF5 files. Check this section first when an old file looks different.

Add a line under **Unreleased** in the same pull request as the change. At release time, rename **Unreleased** to the new version and date.

## [Unreleased]

## [0.1.1] - 12/9/2026

### Fixed
- Correct file_handler.py in order to actually record the time array from the scope 
- This change bumps the file format to v1.2

### Data Format
- **1.2**: time_array is now saved to hdf5 file, placeholder zeros array is no longer what is left recorded

## [0.1.0] - 12/8/2026

This is the first packaged, versioned release. It is the baseline for everything after it: Cartesian XY probe scans with LeCroy acquisition to HDF5, plus the magnet field-line calculator. See [[180E DAQ]] for the feature overview and [[180E DAQ - Known Issues]] for what is still broken.

### Added
- `pyproject.toml`: install with `pip install -e ".[vicp]"` and start with the `daq180e` command (or `python -m daq180e`, or `python main.py`).
- Version numbers come from git tags (setuptools-scm). The version is shown by `daq180e --version` and in the window title.
- `--config PATH` option to use a different `network_setup.json`.
- README, `.gitignore`, pull-request checklist, this changelog and [[180E DAQ - Versioning and Releases]].
- `requirements-pi.txt` for the Raspberry Pi edge code.

### Changed
- Package renamed and moved from `gui_tester/` to `src/daq180e/`; imports are now `from daq180e…`.
- `requirements.txt` replaced by the dependency list in `pyproject.toml`: PyQt6 instead of PyQt5, and the `setuptools<82` pin is no longer needed.
- The *Select Device* menu shows configuration names instead of file paths.
- The old `main.py` moved into the package as `daq180e/app.py`; the root `main.py` is now a three-line launcher.

### Removed
- `archived/`, `cleanup/` and the empty `src/machineDaqApp/` (still in git history; see [[180E DAQ - Legacy Code]]).
- Compiled `.pyc` files that had been committed in 2020.

### Fixed
- The program no longer has to be started from the repository root. Bundled files are found relative to the package.
- The Magnets tab field calculation finds its field maps; it used to look in `./data/` and fail with `FileNotFoundError`.
- `SyntaxWarning: invalid escape sequence` from a Windows path in the `wavesurfer.py` docstring.

### Data format
- **1.1**: adds the root attributes `file_format_version`, `software_version`, `git_commit` and `git_describe`. Everything else is unchanged from 1.0, so readers written for 1.0 still work.
