# Copyright (c) 2026 Antmicro
# SPDX-License-Identifier: Apache-2.0

import os
import subprocess
import sys

import ruamel.yaml

from omnibus import InterconnectBuilder

from tests.filediff import filediff


# These tests check whether topwrap backend operates properly
class TestTopwrapBackend:
    def _test(self, name, icname=None):
        subprocess.call("rm -fr tests/out/src/* tests/out/modules/* tests/out/interfaces/*", shell=True)
        subprocess.call("rm -f tests/out/*yml tests/out/*core tests/out/*f", shell=True)

        ic = InterconnectBuilder(frontend="yaml", backend="topwrap_pulpplatform")
        ic.read_yaml(f"examples/{name}.yml")
        ic.process()
        ic.generate("tests/out/")
        assert len(ic.errors) == 0
        os.sync()

        assert not filediff(
            f"tests/out/{icname if icname else name}.yml",
            f"tests/ideal/backend/topwrap/{name}.yml",
        )

    def test_simple(self):
        self._test("simple")

        assert os.path.isfile("tests/out/src/axi_crossbar_main.sv")
        assert os.path.isfile("tests/out/src/axi_prconv_axi_axilite.sv")

    # NOTE: this test is not full until address maps specific to source are implemented
    def test_spec(self):
        self._test("spec", "MyInterconnect")

        assert os.path.isfile("tests/out/src/axi_crossbar_sb_cpu.sv")
        assert os.path.isfile("tests/out/src/axi_crossbar_sb_lpp.sv")
        assert os.path.isfile("tests/out/src/axi_cdc_wrapper.sv")
        assert os.path.isfile("tests/out/src/axi_buffer_wrapper.sv")
        assert os.path.isfile("tests/out/src/axi_prconv_axi_apb.sv")
        assert os.path.isfile("tests/out/interfaces/interfaces/apb.yml")

    # NOTE: this test is not full until routing in multipath interconnects is implemented
    def test_butterfly(self):
        self._test("butterfly")

        assert os.path.isfile("tests/out/src/axi_crossbar_x00.sv")
        assert os.path.isfile("tests/out/src/axi_crossbar_x01.sv")
        assert os.path.isfile("tests/out/src/axi_crossbar_x02.sv")
        assert os.path.isfile("tests/out/src/axi_crossbar_x03.sv")
        assert os.path.isfile("tests/out/src/axi_crossbar_x10.sv")
        assert os.path.isfile("tests/out/src/axi_crossbar_x11.sv")
        assert os.path.isfile("tests/out/src/axi_crossbar_x12.sv")
        assert os.path.isfile("tests/out/src/axi_crossbar_x13.sv")
        assert os.path.isfile("tests/out/src/axi_crossbar_x20.sv")
        assert os.path.isfile("tests/out/src/axi_crossbar_x21.sv")
        assert os.path.isfile("tests/out/src/axi_crossbar_x22.sv")
        assert os.path.isfile("tests/out/src/axi_crossbar_x23.sv")

    def test_prefix(self, tmp_path, monkeypatch):
        (tmp_path / "src").mkdir()
        ic = InterconnectBuilder(frontend="yaml", backend="topwrap_pulpplatform")
        ic.read_yaml(os.path.abspath("examples/simple.yml"))
        ic.process()
        monkeypatch.chdir(tmp_path)
        ic.generate(str(tmp_path), "ic0")
        assert len(ic.errors) == 0

        assert os.path.isfile(tmp_path / "ic0_simple.yml")
        assert os.path.isfile(tmp_path / "src" / "ic0_axi_crossbar_main.sv")
        assert os.path.isfile(tmp_path / "src" / "axi_prconv_axi_axilite.sv")

    def test_xbar_config(self, tmp_path, monkeypatch):
        (tmp_path / "src").mkdir()
        ic = InterconnectBuilder(frontend="yaml", backend="topwrap_pulpplatform")
        ic.read_yaml(os.path.abspath("tests/spec/xbar_config.yml"))
        ic.process()
        monkeypatch.chdir(tmp_path)
        ic.generate(str(tmp_path))
        assert len(ic.errors) == 0

        near = (tmp_path / "src" / "axi_crossbar_near.sv").read_text()
        far = (tmp_path / "src" / "axi_crossbar_far.sv").read_text()
        # from default, the rest keeps the generator defaults
        for line in (
            "NO_LATENCY,",
            "MaxMstTrans:        2,",
            "MaxSlvTrans:        6,",
            "FallThrough:        1'b0,",
        ):
            assert line in near
        # overridden in the crossbar
        for line in (
            "CUT_ALL_PORTS,",
            "MaxMstTrans:        2,",
            "MaxSlvTrans:        3,",
            "FallThrough:        1'b1,",
        ):
            assert line in far

    def test_lite(self, tmp_path, monkeypatch):
        (tmp_path / "src").mkdir()
        ic = InterconnectBuilder(frontend="yaml", backend="topwrap_pulpplatform")
        ic.read_yaml(os.path.abspath("tests/sim/specs/lite_xbar.yml"))
        ic.process()
        monkeypatch.chdir(tmp_path)
        ic.generate(str(tmp_path))
        assert len(ic.errors) == 0

        src = tmp_path / "src"
        assert "axi_lite_xbar" in (src / "axi_crossbar_main.sv").read_text()
        for name in [
            "axi4lite_cdc",
            "axi4lite_dw_conv",
            "axi4lite_register",
            "axi4lite_to_apb3",
            "axi4lite_to_axi4",
        ]:
            assert f"module {name} " in (src / f"{name}.sv").read_text()
        assert os.path.isfile(tmp_path / "interfaces" / "interfaces" / "apb.yml")

        tree = ruamel.yaml.YAML(typ="safe").load(tmp_path / "lite_xbar.yml")
        ports = tree["connections"]["ports"]
        params = {name: ip["parameters"] for name, ip in tree["ips"].items()}
        assert ports["cdc_main_slow_clk_to_slow_clk_slow"] == {
            "src_clk_i": "clk_i",
            "src_rst_ni": "rst_ni",
            "dst_clk_i": "clk_slow_i",
            "dst_rst_ni": "rst_slow_ni",
        }
        assert params["dw_conv_main_wide_32_to_wide_64"] == {
            "AxiAddrWidth": 32,
            "AxiSrcPortDataWidth": 32,
            "AxiDstPortDataWidth": 64,
        }
        # axi_lite_to_axi has no clock
        assert ports["pr_conv_main_mem_axi4lite_to_mem_axi4"] == {}
        assert params["pr_conv_main_mem_axi4lite_to_mem_axi4"] == {
            "AxiAddrWidth": 32,
            "AxiDataWidth": 32,
            "AxiIdWidth": 1,
        }
        assert params["pr_conv_main_apb_axi4lite_to_apb_apb3"] == {
            "AxiAddrWidth": 32,
            "AxiDataWidth": 32,
        }

    def test_asoca(self):
        self._test("asoca", "ASoCaInt")

        assert os.path.isfile("tests/out/src/axi_crossbar_main.sv")
        assert os.path.isfile("tests/out/src/axi_cdc_wrapper.sv")
        assert os.path.isfile("tests/out/src/axi_dw_conv_wrapper.sv")
        assert os.path.isfile("tests/out/src/axi_prconv_axi_axilite.sv")
        assert os.path.isfile("tests/out/src/axi_prconv_axi_apb.sv")
        assert os.path.isfile("tests/out/src/axi_prconv_axi_ahb.sv")
        assert os.path.isfile("tests/out/src/axi_prconv_fifo.sv")
        assert os.path.isfile("tests/out/interfaces/interfaces/apb.yml")
        assert os.path.isfile("tests/out/interfaces/interfaces/ahb.yml")
