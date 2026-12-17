"""The pinned retail image's section map, so the gate can name the region an address falls in.

The table is the section headers of baseline/game.dat 1.06 (SHA-256 f008b587...6a7640), copied once. The gate
reads only this table and never opens the retail image; test_ratchets_v4 checks the table against the image
when one is present.
"""

import re

IMAGE_BASE = 0x400000
SIZE_OF_IMAGE = 0xADA000
# (name, RVA, virtual size)
SECTIONS = (
    ('.text', 0x1000, 0x7B8CE2),
    ('.rdata', 0x7BA000, 0x1E9783),
    ('.data', 0x9A4000, 0x7F314),
    ('STLPORT_', 0xA24000, 0x20),
    ('rts.ver', 0xA25000, 0x200),
    ('.rsrc', 0xA26000, 0x55C8),
)
# An 8-digit hex run that starts with 00 and ends the hex digits, after a non-digit: 005C815B in method_005C815B,
# 00123456 in g_Va00123456 and 00401000 in BFME2_RVA00401000.
ADDRESS_RUN = re.compile(r'(?<![0-9])00[0-9A-Fa-f]{6}(?![0-9A-Fa-f])')


def region(value):
    """The section an address falls in, read as an RVA below the image size and as a VA from the image base;
    'image' for a mapped gap, None outside the image."""
    for rva in (value, value - IMAGE_BASE):
        if 0 <= rva < SIZE_OF_IMAGE:
            for name, start, size in SECTIONS:
                if start <= rva < start + size:
                    return name
            return 'image'
    return None


def address_runs(identifier):
    """(run, region) for each 00-prefixed 8-hex address run embedded in IDENTIFIER."""
    return [(run, region(int(run, 16))) for run in ADDRESS_RUN.findall(identifier)]
