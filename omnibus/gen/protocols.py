# Copyright (c) 2026 Antmicro
# SPDX-License-Identifier: Apache-2.0

# Flat signals of each protocol, in port order, as
# (port name suffix, request/response struct field, width, driven by subordinate, tie-off value)
# widths are numbers, with 0 for a scalar, or SystemVerilog expressions,
# signals with a tie-off value have no port


def axi4(addr_width, data_width, id_width):
    strb_width = data_width // 8 if isinstance(data_width, int) else f"({data_width})/8"
    return [
        ("awid", "aw.id", id_width, False, None),
        ("awaddr", "aw.addr", addr_width, False, None),
        ("awlen", "aw.len", 8, False, None),
        ("awsize", "aw.size", 3, False, None),
        ("awburst", "aw.burst", 2, False, None),
        ("awlock", "aw.lock", 0, False, None),
        ("awcache", "aw.cache", 4, False, None),
        ("awprot", "aw.prot", 3, False, None),
        ("awregion", "aw.region", 4, False, None),
        ("awqos", "aw.qos", 4, False, None),
        ("awatop", "aw.atop", 6, False, "6'd0"),
        ("awvalid", "aw_valid", 0, False, None),
        ("awready", "aw_ready", 0, True, None),
        ("arid", "ar.id", id_width, False, None),
        ("araddr", "ar.addr", addr_width, False, None),
        ("arlen", "ar.len", 8, False, None),
        ("arsize", "ar.size", 3, False, None),
        ("arburst", "ar.burst", 2, False, None),
        ("arlock", "ar.lock", 0, False, None),
        ("arcache", "ar.cache", 4, False, None),
        ("arprot", "ar.prot", 3, False, None),
        ("arregion", "ar.region", 4, False, None),
        ("arqos", "ar.qos", 4, False, None),
        ("arvalid", "ar_valid", 0, False, None),
        ("arready", "ar_ready", 0, True, None),
        ("wdata", "w.data", data_width, False, None),
        ("wstrb", "w.strb", strb_width, False, None),
        ("wlast", "w.last", 0, False, None),
        ("wvalid", "w_valid", 0, False, None),
        ("wready", "w_ready", 0, True, None),
        ("bid", "b.id", id_width, True, None),
        ("bresp", "b.resp", 2, True, None),
        ("bvalid", "b_valid", 0, True, None),
        ("bready", "b_ready", 0, False, None),
        ("rid", "r.id", id_width, True, None),
        ("rdata", "r.data", data_width, True, None),
        ("rresp", "r.resp", 2, True, None),
        ("rlast", "r.last", 0, True, None),
        ("rvalid", "r_valid", 0, True, None),
        ("rready", "r_ready", 0, False, None),
    ]


def axi4lite(addr_width, data_width):
    strb_width = data_width // 8 if isinstance(data_width, int) else f"({data_width})/8"
    return [
        ("awaddr", "aw.addr", addr_width, False, None),
        ("awprot", "aw.prot", 3, False, None),
        ("awvalid", "aw_valid", 0, False, None),
        ("awready", "aw_ready", 0, True, None),
        ("araddr", "ar.addr", addr_width, False, None),
        ("arprot", "ar.prot", 3, False, None),
        ("arvalid", "ar_valid", 0, False, None),
        ("arready", "ar_ready", 0, True, None),
        ("wdata", "w.data", data_width, False, None),
        ("wstrb", "w.strb", strb_width, False, None),
        ("wvalid", "w_valid", 0, False, None),
        ("wready", "w_ready", 0, True, None),
        ("bresp", "b.resp", 2, True, None),
        ("bvalid", "b_valid", 0, True, None),
        ("bready", "b_ready", 0, False, None),
        ("rdata", "r.data", data_width, True, None),
        ("rresp", "r.resp", 2, True, None),
        ("rvalid", "r_valid", 0, True, None),
        ("rready", "r_ready", 0, False, None),
    ]


def apb3(addr_width, data_width):
    strb_width = data_width // 8 if isinstance(data_width, int) else f"({data_width})/8"
    return [
        ("paddr", "paddr", addr_width, False, None),
        ("pprot", "pprot", 3, False, None),
        ("psel", "psel", 0, False, None),
        ("penable", "penable", 0, False, None),
        ("pwrite", "pwrite", 0, False, None),
        ("pwdata", "pwdata", data_width, False, None),
        ("pstrb", "pstrb", strb_width, False, None),
        ("pready", "pready", 0, True, None),
        ("prdata", "prdata", data_width, True, None),
        ("pslverr", "pslverr", 0, True, None),
    ]
