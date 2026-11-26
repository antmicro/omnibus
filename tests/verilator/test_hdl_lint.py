# Copyright (c) 2026 Antmicro
# SPDX-License-Identifier: Apache-2.0

# Lints the generated modules against the pulp sources from the omnibus/third_party submodules

import shutil
import subprocess
from pathlib import Path

import pytest

import omnibus
from omnibus.gen import WRAPPERS, generate_crossbar, generate_wrapper

PULP = Path(omnibus.__file__).parent / "third_party"

pytestmark = pytest.mark.skipif(not shutil.which("verilator"), reason="needs verilator")

MANAGERS = {"s0": [(0x0, 0x1000), (0x3000, 0x1000)], "s1": [(0x1000, 0x2000)]}

# (module, SystemVerilog, verilator parameter overrides)
CASES = [
    (
        "xbar",
        generate_crossbar("xbar", "axi4", ["m0", "m1"], MANAGERS, 32, 64, 2, "test"),
        [],
    ),
    (
        "lite_xbar",
        generate_crossbar(
            "lite_xbar", "axi4lite", ["m0", "m1"], MANAGERS, 32, 32, None, "test"
        ),
        [],
    ),
    *[
        (
            f"{protocol}_xbar_min",
            generate_crossbar(
                f"{protocol}_xbar_min",
                protocol,
                ["m0", "m1"],
                MANAGERS,
                32,
                32,
                1,
                "test",
                latency="none",
                max_manager_transactions=1,
                max_subordinate_transactions=1,
                fall_through=True,
            ),
            [],
        )
        for protocol in ("axi4", "axi4lite")
    ],
    *[(*generate_wrapper(*wrapper, "test"), []) for wrapper in sorted(WRAPPERS)],
    (
        *generate_wrapper("dw_conv", "axi4lite", "axi4lite", "test"),
        ["-GAxiSrcPortDataWidth=64", "-GAxiDstPortDataWidth=32"],
    ),
    (
        *generate_wrapper("dw_conv", "axi4lite", "axi4lite", "test"),
        ["-GAxiSrcPortDataWidth=32", "-GAxiDstPortDataWidth=128"],
    ),
]


@pytest.mark.parametrize(
    "module, sv, params", CASES, ids=[f"{c[0]}{''.join(c[2])}" for c in CASES]
)
def test_lint(tmp_path, module, sv, params):
    src = tmp_path / f"{module}.sv"
    src.write_text(sv)
    res = subprocess.run(
        [
            "verilator",
            "--lint-only",
            "-Wall",
            "-Wno-fatal",
            # pulp flops reset asynchronously, their assertions use the reset synchronously
            "-Wno-SYNCASYNCNET",
            "+define+COMMON_CELLS_NO_DEPRECATED_WARNINGS",
            f"+incdir+{PULP}/axi/include",
            f"+incdir+{PULP}/common_cells/include",
            f"{PULP}/axi/src/axi_pkg.sv",
            f"{PULP}/common_cells/src/cc_pkg.sv",
            f"{PULP}/common_cells/src/deprecated/cf_math_pkg.sv",
            # the generated modules use its macros without including it
            f"{PULP}/axi/include/axi/typedef.svh",
            # holds more than one module, so it is not found by its name
            f"{PULP}/common_cells/src/cc_cdc_fifo_gray.sv",
            "-y",
            f"{PULP}/axi/src",
            "-y",
            f"{PULP}/common_cells/src",
            "-y",
            f"{PULP}/tech_cells_generic/src/rtl",
            *params,
            str(src),
            "--top-module",
            module,
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    # pulp sources have warnings of their own, only the generated module has to be clean
    problems = [
        line
        for line in res.stderr.splitlines()
        if line.startswith("%Error")
        or (line.startswith("%Warning") and f" {src}:" in line)
    ]
    assert res.returncode == 0 and not problems, res.stderr
