# Copyright (c) 2026 Antmicro
# SPDX-License-Identifier: Apache-2.0

# Flat signals of each protocol, in port order, as
# (channel, name, width, driven by subordinate, tie-off value)
# width 0 is a scalar, signals with a tie-off value have no port


def axi4(addr_width, data_width, id_width):
    return [
        ("aw", "id", id_width, False, None),
        ("aw", "addr", addr_width, False, None),
        ("aw", "len", 8, False, None),
        ("aw", "size", 3, False, None),
        ("aw", "burst", 2, False, None),
        ("aw", "lock", 0, False, None),
        ("aw", "cache", 4, False, None),
        ("aw", "prot", 3, False, None),
        ("aw", "region", 4, False, None),
        ("aw", "qos", 4, False, None),
        ("aw", "atop", 6, False, "6'd0"),
        ("aw", "valid", 0, False, None),
        ("aw", "ready", 0, True, None),
        ("ar", "id", id_width, False, None),
        ("ar", "addr", addr_width, False, None),
        ("ar", "len", 8, False, None),
        ("ar", "size", 3, False, None),
        ("ar", "burst", 2, False, None),
        ("ar", "lock", 0, False, None),
        ("ar", "cache", 4, False, None),
        ("ar", "prot", 3, False, None),
        ("ar", "region", 4, False, None),
        ("ar", "qos", 4, False, None),
        ("ar", "valid", 0, False, None),
        ("ar", "ready", 0, True, None),
        ("w", "data", data_width, False, None),
        ("w", "strb", data_width // 8, False, None),
        ("w", "last", 0, False, None),
        ("w", "valid", 0, False, None),
        ("w", "ready", 0, True, None),
        ("b", "id", id_width, True, None),
        ("b", "resp", 2, True, None),
        ("b", "valid", 0, True, None),
        ("b", "ready", 0, False, None),
        ("r", "id", id_width, True, None),
        ("r", "data", data_width, True, None),
        ("r", "resp", 2, True, None),
        ("r", "last", 0, True, None),
        ("r", "valid", 0, True, None),
        ("r", "ready", 0, False, None),
    ]
