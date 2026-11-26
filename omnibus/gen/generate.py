# Copyright (c) 2026 Antmicro
# SPDX-License-Identifier: Apache-2.0

import math

import jinja2

from . import protocols

env = jinja2.Environment(
    loader=jinja2.PackageLoader("omnibus.gen"),
    trim_blocks=True,
    lstrip_blocks=True,
    keep_trailing_newline=True,
    undefined=jinja2.StrictUndefined,
)

#: (kind, source protocol, destination protocol) of the wrappers generate_wrapper() provides
WRAPPERS = {
    ("cdc", "axi4lite", "axi4lite"),
    ("register", "axi4lite", "axi4lite"),
    ("dw_conv", "axi4lite", "axi4lite"),
    ("pr_conv", "axi4lite", "axi4"),
    ("pr_conv", "axi4lite", "apb3"),
}

#: crossbar latency modes, the spill registers they add, and their axi_pkg::xbar_latency_e names
LATENCIES = {
    "none": "NO_LATENCY",
    "sub_ax": "CUT_SLV_AX",
    "mgr_ax": "CUT_MST_AX",
    "all_ax": "CUT_ALL_AX",
    "sub_ports": "CUT_SLV_PORTS",
    "mgr_ports": "CUT_MST_PORTS",
    "all_ports": "CUT_ALL_PORTS",
}


def generate_crossbar(
    name,
    protocol,
    subordinates,
    managers,
    addr_width,
    data_width,
    id_width,
    version,
    latency="all_ax",
    max_manager_transactions=10,
    max_subordinate_transactions=6,
    fall_through=False,
):
    """
    Returns SystemVerilog of module `name` wrapping axi_xbar or axi_lite_xbar with flat ports

    protocol     - axi4 or axi4lite
    subordinates - names of the crossbar ports managers connect to
    managers     - {port name: [(base, size), ...]}, address ranges of the crossbar ports
                   subordinates connect to
    id_width     - ID width of the AXI4 subordinate ports, manager ports are wider by
                   log2 of the number of subordinate ports; unused for axi4lite
    version      - version of the calling tool, printed in the header
    latency      - spill registers on the address channels (ax) or all channels (ports)
                   of the subordinate (sub), manager (mgr) or all ports, see LATENCIES
    max_manager_transactions     - transactions each connected manager can have in flight
    max_subordinate_transactions - transactions each connected subordinate can have in flight
    fall_through - FIFOs routing the responses and write data in fall-through mode, saves
                   the cycle W waits after AW for its route
    """
    if latency not in LATENCIES:
        raise ValueError(f"unknown latency '{latency}', see LATENCIES")
    cfg = {
        "latency": LATENCIES[latency],
        "max_mst_trans": max_manager_transactions,
        "max_slv_trans": max_subordinate_transactions,
        "fall_through": int(fall_through),
    }
    rules = [
        (idx, base, size)
        for idx, ranges in enumerate(managers.values())
        for base, size in ranges
    ]

    if protocol == "axi4lite":
        return env.get_template("axi4lite_crossbar.sv.j2").render(
            name=name,
            version=version,
            subordinates=subordinates,
            managers=managers,
            addr_width=addr_width,
            data_width=data_width,
            signals=protocols.axi4lite(addr_width, data_width),
            rules=rules,
            **cfg,
        )

    sub_signals = protocols.axi4(addr_width, data_width, id_width)
    mgr_signals = protocols.axi4(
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
        rules=rules,
        **cfg,
    )


def generate_wrapper(kind, src_protocol, dst_protocol, version):
    """
    Returns (module name, SystemVerilog) of a module wrapping a single pulp component with
    flat `src` (subordinate) and `dst` (manager) ports

    The module is the same for every use, it is configured only by its parameters:
    AxiAddrWidth, AxiDataWidth (AxiSrcPortDataWidth and AxiDstPortDataWidth for dw_conv)
    and AxiIdWidth when one of the ports is AXI4

    kind    - cdc, register, dw_conv or pr_conv, see WRAPPERS for the supported protocols
    version - version of the calling tool, printed in the header
    """
    if (kind, src_protocol, dst_protocol) not in WRAPPERS:
        raise ValueError(
            f"no {kind} wrapper from {src_protocol} to {dst_protocol}, see WRAPPERS"
        )

    if kind == "pr_conv":
        name = template = f"{src_protocol}_to_{dst_protocol}"
    else:
        name, template = f"{src_protocol}_{kind}", kind

    src_data, dst_data = "AxiDataWidth", "AxiDataWidth"
    if kind == "dw_conv":
        src_data, dst_data = "AxiSrcPortDataWidth", "AxiDstPortDataWidth"

    def signals(protocol, data_width):
        if protocol == "axi4":
            return protocols.axi4("AxiAddrWidth", data_width, "AxiIdWidth")
        return getattr(protocols, protocol)("AxiAddrWidth", data_width)

    parameters = ["AxiAddrWidth", *dict.fromkeys([src_data, dst_data])]
    if "axi4" in (src_protocol, dst_protocol):
        parameters.append("AxiIdWidth")

    return name, env.get_template(f"{template}.sv.j2").render(
        name=name,
        version=version,
        protocol=src_protocol,
        parameters=parameters,
        src_signals=signals(src_protocol, src_data),
        dst_signals=signals(dst_protocol, dst_data),
    )
