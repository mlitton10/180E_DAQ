"""Convenience launcher so `python main.py` keeps working.

Equivalent to the `daq180e` command. Needs the package installed first:
    pip install -e ".[vicp]"
"""
from daq180e.app import main

if __name__ == '__main__':
    main()
