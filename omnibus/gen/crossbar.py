# Copyright (c) 2026 Antmicro
# SPDX-License-Identifier: Apache-2.0

import math

import jinja2

from .protocols import axi4

env = jinja2.Environment(
    loader=jinja2.PackageLoader("omnibus_gen"),
    trim_blocks=True,
    lstrip_blocks=True,
    keep_trailing_newline=True,
    undefined=jinja2.StrictUndefined,
)


def generate_crossbar(
    name, subordinates, managers, addr_width, data_width, id_width, version
):
    """
    Returns SystemVerilog of module `name` wrapping axi_xbar with flat ports

    subordinates - names of the crossbar ports managers connect to
    managers     - {port name: [(base, size), ...]}, address ranges of the crossbar ports
                   subordinates connect to
    id_width     - ID width of the subordinate ports, manager ports are wider by
                   log2 of the number of subordinate ports
    version      - version of the calling tool, printed in the header
    """
    sub_signals = axi4(addr_width, data_width, id_width)
    mgr_signals = axi4(
        addr_width, data_width, id_width + math.ceil(math.log2(len(subordinates)))
    )
    return env.get_template("axi4_crossbar.sv.j2").render(
        name=name,
        version=version,
        subordinates=subordinates,
        managers=managers,
        addr_width=addr_width,
        data_width=data_width,
        id_width=id_width,
        sub_signals=sub_signals,
        mgr_signals=mgr_signals,
        range_width=max(
            len(f"[{width - 1}:0]")
            for _, _, width, _, tie in sub_signals + mgr_signals
            if width and not tie
        ),
        rules=[
            (idx, base, size)
            for idx, ranges in enumerate(managers.values())
            for base, size in ranges
        ],
    )
