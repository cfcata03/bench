# bench

A lightweight terminal system monitor built with Python and curses.

![bench screenshot](screenshots/bench.svg)

## Features

- **CPU** — overall usage + per-core bars with live clock speed
- **Memory** — RAM and swap with used / total breakdown
- **Disk** — usage bars for all mounted partitions
- **Network** — live receive and send rates
- **Processes** — sorted by CPU%, fills the remaining terminal height
- Color-coded bars: green → yellow → red as usage crosses 50% / 80%
- Refreshes every second, zero dependencies beyond `psutil`

## Requirements

- Python 3.9+
- [psutil](https://github.com/giampaolo/psutil)

## Run

```sh
git clone https://github.com/cfcata03/bench
cd bench
./run.sh
```

`run.sh` creates a virtual environment and installs `psutil` automatically on first run.

Or manually:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install psutil
python3 bench.py
```

## Keybindings

| Key | Action |
|-----|--------|
| `q` / `Q` / `Esc` | Quit |

## Stack

- Python 3
- curses (stdlib)
- psutil
