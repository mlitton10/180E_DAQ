# daq180e

Data acquisition and experiment control for the 180E plasma device. The program:

- moves a two-axis (XY) probe drive (Applied Motion motors over Ethernet)
- records LeCroy WaveSurfer traces over VISA/VICP at each position
- saves the traces to HDF5 files
- computes magnet field lines for the three magnet power supplies

## Install

Requires Python ≥ 3.10.

```bash
git clone https://github.com/mlitton10/180E_DAQ.git
cd 180E_DAQ
python3 -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -e ".[vicp]"            # drop [vicp] if NI-VISA + LeCroy VICP Passport is installed
```

## Run

```bash
daq180e                             # or: python -m daq180e   or: python main.py
daq180e --config my_network.json    # use different device IP addresses
daq180e --version
```

## Documentation

The `docs/` folder is an Obsidian-ready set of notes. Start at [`docs/180E DAQ.md`](docs/180E%20DAQ.md).

- What changed between versions: [`docs/180E DAQ - Changelog.md`](docs/180E%20DAQ%20-%20Changelog.md)
- How versions and releases work: [`docs/180E DAQ - Versioning and Releases.md`](docs/180E%20DAQ%20-%20Versioning%20and%20Releases.md)
