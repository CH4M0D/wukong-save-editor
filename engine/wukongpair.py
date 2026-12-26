# Wukong Save Editor - a modified version of Save Garage (Copyright (C) 2026 NotHGM and contributors).
# GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Pairing with the PS5 under our own name: runs vendor/poc's dt_pair exactly as it is, with the name the PS5 lists in
Data Transfer set to brand.PAIR_NAME ("Wukong Save Editor Pairing") instead of its built-in "Save Garage Pairing".

    python engine/main.py --mod wukongpair -      (JSON options on standard input, as for poc.dt_pair)

The name is the text after "host-name:" in the PS5's discovery reply, the same line vendor/poc's dt_source fills from
DT_HOST_NAME when a save is sent back (brand.TRANSFER_NAME), so no framing changes. dt_pair reads HOST_NAME and emit()
when it runs, so setting them here is enough; vendor/poc itself is never edited (CLAUDE.md). Its status lines name the
app too, so the log shows our names."""
import sys

import brand
from poc import dt_pair

NAME = brand.PAIR_NAME.encode('ascii')
if not 1 <= len(NAME) <= 32 or any(b < 0x20 or b == 0x7F for b in NAME):     # what the PS5 takes (dt_source's rule)
    raise ValueError('pairing name must be 1-32 printable ASCII characters')

_emit = dt_pair.emit


def ours(text):
    """dt_pair's words with our names in them."""
    return text.replace('Save Garage Pairing', brand.PAIR_NAME).replace('Save Garage', brand.APP_NAME)


def emit(kind, **values):
    if isinstance(values.get('message'), str):
        values['message'] = ours(values['message'])
    _emit(kind, **values)


def install():
    dt_pair.HOST_NAME = NAME
    dt_pair.emit = emit


if __name__ == '__main__':
    install()
    sys.argv = ['poc.dt_pair'] + sys.argv[1:]
    dt_pair.main()
