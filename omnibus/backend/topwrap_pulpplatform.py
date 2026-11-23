# Copyright (c) 2026 Antmicro
# SPDX-License-Identifier: Apache-2.0

import functools
import os
import shutil
from importlib import resources

import ruamel.yaml
from omnibus_gen import WRAPPERS, generate_crossbar, generate_wrapper

from ..types import MappedComponent
from ..version import omnibus_version

filelist = []


def set_clock_and_reset(ports, clk, prefix=""):
    clk = clk.removeprefix("clk_")
    clk = clk.removeprefix("clk")

    if len(clk) > 0:
        ports[f"{prefix}clk_i"] = f"clk_{clk}_i"
        ports[f"{prefix}rst_ni"] = f"rst_{clk}_ni"
    else:
        ports[f"{prefix}clk_i"] = "clk_i"
        ports[f"{prefix}rst_ni"] = "rst_ni"


class PulpCrossbar(MappedComponent):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.core = f"axi_crossbar_{self.name}"

    def generate_verilog(self, outdir, exists, errors, warns):
        managers = {}
        for portname in sorted(self.dstports):
            ranges = [
                (entry.base, entry.size)
                for entry in self.address_map
                if entry.dest == portname
            ]

            if len(ranges) == 0:
                warns.append(
                    f"WARNING: lack of addresses in crossbars {self.name} leading to port {portname}"
                )
            for _, size in ranges:
                if size == 0:
                    warns.append(
                        f"WARNING: address range of size 0 in crossbar {self.name} leading to port {portname}"
                    )

            managers[portname] = ranges

        # unset ones keep the omnibus-gen defaults
        config = {}
        for key in (
            "latency",
            "max_manager_transactions",
            "max_subordinate_transactions",
            "fall_through",
        ):
            val = self.attributes.get(f"xbar_{key}", self.defattr.get(f"xbar_{key}"))
            if val is not None:
                config[key] = val

        srcattr = next(iter(self.srcports.values())).attributes
        filename = os.path.join("src", f"{self.core}.sv")
        with open(os.path.join(outdir, filename), "w") as file:
            file.write(
                generate_crossbar(
                    self.core,
                    srcattr["protocol"],
                    sorted(self.srcports),
                    managers,
                    self.glbattr["addr_width"],
                    srcattr["data_width"],
                    srcattr["id_width"],
                    omnibus_version(),
                    **config,
                )
            )

        filelist.append(filename)

    def generate_hierarchy(self, ports, params):
        set_clock_and_reset(
            ports, next(iter(self.srcports.values())).attributes["clock"]
        )


class PulpCDC(MappedComponent):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.core = "axi_cdc_wrapper"

    def generate_verilog(self, outdir, exists, errors, warns):
        if exists.get("PulpCDC"):
            return
        exists["PulpCDC"] = True

        src = os.path.join(resources.files("omnibus"), "wrappers", "pulp_platform")
        dst = os.path.join(outdir, "src")

        filename = f"{self.core}.sv"
        shutil.copyfile(os.path.join(src, filename), os.path.join(dst, filename))

        filelist.append(str(os.path.join("src", filename)))

    def generate_hierarchy(self, ports, params):
        srcattr = next(iter(self.srcports.values())).attributes
        dstattr = next(iter(self.dstports.values())).attributes

        set_clock_and_reset(ports, srcattr["clock"], prefix="src_")
        set_clock_and_reset(ports, dstattr["clock"], prefix="dst_")

        params["AxiDataWidth"] = srcattr["data_width"]
        params["AxiIdWidth"] = srcattr["id_width"]

        params["AxiAddrWidth"] = self.glbattr["addr_width"]


class PulpDWConv(MappedComponent):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.core = "axi_dw_conv_wrapper"

    def generate_verilog(self, outdir, exists, errors, warns):
        if exists.get("PulpDWConv"):
            return
        exists["PulpDWConv"] = True

        src = os.path.join(resources.files("omnibus"), "wrappers", "pulp_platform")
        dst = os.path.join(outdir, "src")

        filename = f"{self.core}.sv"
        shutil.copyfile(
            os.path.join(src, filename),
            os.path.join(dst, filename),
        )

        filelist.append(str(os.path.join("src", filename)))

    def generate_hierarchy(self, ports, params):
        srcattr = next(iter(self.srcports.values())).attributes
        dstattr = next(iter(self.dstports.values())).attributes

        set_clock_and_reset(ports, srcattr["clock"])

        params["AxiMaxReads"] = srcattr.get(
            "axi_max_reads", self.defattr["axi_max_reads"]
        )

        params["AxiSrcPortDataWidth"] = srcattr["data_width"]
        params["AxiDstPortDataWidth"] = dstattr["data_width"]
        params["AxiIdWidth"] = srcattr["id_width"]

        params["AxiAddrWidth"] = self.glbattr["addr_width"]


class IWConv(MappedComponent):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.core = "axi_idwidth_expander"

    def generate_verilog(self, outdir, exists, errors, warns):
        if exists.get("IWConv"):
            return
        exists["IWConv"] = True

        src = os.path.join(resources.files("omnibus"), "modules")
        dst = os.path.join(outdir, "src")

        filename = f"{self.core}.sv"
        shutil.copyfile(
            os.path.join(src, filename),
            os.path.join(dst, filename),
        )

        filelist.append(str(os.path.join("src", filename)))

    def generate_hierarchy(self, ports, params):
        srcattr = next(iter(self.srcports.values())).attributes

        set_clock_and_reset(ports, srcattr["clock"])

        params["AxiMaxReads"] = srcattr.get(
            "axi_max_reads", self.defattr["axi_max_reads"]
        )

        params["AxiDataWidth"] = srcattr["data_width"]
        params["AxiSrcIdWidth"] = srcattr["id_width"]
        params["AxiDstIdWidth"] = srcattr["id_width"]

        params["AxiAddrWidth"] = self.globals["addr_width"]


class PulpPrAXIAPB(MappedComponent):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.core = "axi_prconv_axi_apb"

    def generate_verilog(self, outdir, exists, errors, warns):
        if exists.get("PulpPrAXIAPB"):
            return
        exists["PulpPrAXIAPB"] = True

        src = os.path.join(resources.files("omnibus"), "wrappers", "pulp_platform")
        dst = os.path.join(outdir, "src")
        inf = os.path.join(resources.files("omnibus"), "interfaces")
        dstinf = os.path.join(outdir, "interfaces", "interfaces")

        filename = f"{self.core}.sv"
        shutil.copyfile(
            os.path.join(src, filename),
            os.path.join(dst, filename),
        )

        shutil.copyfile(os.path.join(inf, "apb.yml"), os.path.join(dstinf, "apb.yml"))

        filelist.append(str(os.path.join("src", filename)))

    def generate_hierarchy(self, ports, params):
        srcattr = next(iter(self.srcports.values())).attributes

        set_clock_and_reset(ports, srcattr["clock"])

        params["AxiDataWidth"] = srcattr["data_width"]
        params["AxiAddrWidth"] = self.glbattr["addr_width"]

        params["AxiIdWidth"] = srcattr["id_width"]


class PulpPrAXIAXILite(MappedComponent):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.core = "axi_prconv_axi_axilite"

    def generate_verilog(self, outdir, exists, errors, warns):
        if exists.get("PulpPrAXIAXILite"):
            return
        exists["PulpPrAXIAXILite"] = True

        src = os.path.join(resources.files("omnibus"), "wrappers", "pulp_platform")
        dst = os.path.join(outdir, "src")

        filename = f"{self.core}.sv"
        shutil.copyfile(
            os.path.join(src, filename),
            os.path.join(dst, filename),
        )

        filelist.append(str(os.path.join("src", filename)))

    def generate_hierarchy(self, ports, params):
        srcattr = next(iter(self.srcports.values())).attributes

        set_clock_and_reset(ports, srcattr["clock"])

        params["AxiDataWidth"] = srcattr["data_width"]
        params["AxiAddrWidth"] = self.glbattr["addr_width"]

        params["AxiIdWidth"] = srcattr["id_width"]


class PrAXIAHB(MappedComponent):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.core = "axi_prconv_axi_ahb"

    def generate_verilog(self, outdir, exists, errors, warns):
        if exists.get("PulpPrAXIAHB"):
            return
        exists["PulpPrAXIAHB"] = True

        src = os.path.join(resources.files("omnibus"), "modules")
        dst = os.path.join(outdir, "src")
        inf = os.path.join(resources.files("omnibus"), "interfaces")
        dstinf = os.path.join(outdir, "interfaces", "interfaces")

        for filename in (f"{self.core}.sv", "axi_prconv_fifo.sv"):
            shutil.copyfile(
                os.path.join(src, filename),
                os.path.join(dst, filename),
            )
            filelist.append(str(os.path.join("src", filename)))

        shutil.copyfile(os.path.join(inf, "ahb.yml"), os.path.join(dstinf, "ahb.yml"))

    def generate_hierarchy(self, ports, params):
        srcattr = next(iter(self.srcports.values())).attributes

        set_clock_and_reset(ports, srcattr["clock"])

        params["AxiDataWidth"] = srcattr["data_width"]
        params["AxiAddrWidth"] = self.glbattr["addr_width"]
        params["AxiIdWidth"] = srcattr["id_width"]


class PulpRegister(MappedComponent):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.core = "axi_buffer_wrapper"

    def generate_verilog(self, outdir, exists, errors, warns):
        if exists.get("PulpRegister"):
            return
        exists["PulpRegister"] = True

        src = os.path.join(resources.files("omnibus"), "wrappers", "pulp_platform")
        dst = os.path.join(outdir, "src")

        filename = f"{self.core}.sv"
        shutil.copyfile(os.path.join(src, filename), os.path.join(dst, filename))

        filelist.append(str(os.path.join("src", filename)))

    def generate_hierarchy(self, ports, params):
        srcattr = next(iter(self.srcports.values())).attributes

        set_clock_and_reset(ports, srcattr["clock"])

        params["AxiDataWidth"] = srcattr["data_width"]
        params["AxiAddrWidth"] = self.glbattr["addr_width"]

        params["AxiIdWidth"] = srcattr["id_width"]


class GenWrapper(MappedComponent):
    """Component generated by omnibus-gen, one module for all instances configured by parameters"""

    def __init__(self, kind, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.kind = kind

    def generate_verilog(self, outdir, exists, errors, warns):
        src = next(iter(self.srcports.values())).attributes["protocol"]
        dst = next(iter(self.dstports.values())).attributes["protocol"]
        self.core, sv = generate_wrapper(self.kind, src, dst, omnibus_version())
        if exists.get(self.core):
            return
        exists[self.core] = True

        filename = os.path.join("src", f"{self.core}.sv")
        with open(os.path.join(outdir, filename), "w") as file:
            file.write(sv)
        filelist.append(filename)

        if dst == "apb3":
            shutil.copyfile(
                os.path.join(resources.files("omnibus"), "interfaces", "apb.yml"),
                os.path.join(outdir, "interfaces", "interfaces", "apb.yml"),
            )

    def generate_hierarchy(self, ports, params):
        srcattr = next(iter(self.srcports.values())).attributes
        dstattr = next(iter(self.dstports.values())).attributes

        if self.kind == "cdc":
            set_clock_and_reset(ports, srcattr["clock"], prefix="src_")
            set_clock_and_reset(ports, dstattr["clock"], prefix="dst_")
        # axi_lite_to_axi is combinational
        elif self.core != "axi4lite_to_axi4":
            set_clock_and_reset(ports, srcattr["clock"])

        params["AxiAddrWidth"] = self.glbattr["addr_width"]
        if self.kind == "dw_conv":
            params["AxiSrcPortDataWidth"] = srcattr["data_width"]
            params["AxiDstPortDataWidth"] = dstattr["data_width"]
        else:
            params["AxiDataWidth"] = srcattr["data_width"]
        if "axi4" in (srcattr["protocol"], dstattr["protocol"]):
            params["AxiIdWidth"] = dstattr["id_width"]


# component implementations by kind and protocol, by (source, destination) protocol for pr_conv
REGISTRY = {
    "crossbar": {"axi4": PulpCrossbar, "axi4lite": PulpCrossbar},
    "dw_conv": {"axi4": PulpDWConv},
    "cdc": {"axi4": PulpCDC},
    "iw_conv": {"axi4": IWConv},
    "register": {"axi4": PulpRegister},
    "pr_conv": {
        ("axi4", "axi4lite"): PulpPrAXIAXILite,
        ("axi4", "apb3"): PulpPrAXIAPB,
        ("axi4", "ahb3"): PrAXIAHB,
    },
}
for kind, src, dst in sorted(WRAPPERS):
    REGISTRY[kind][(src, dst) if kind == "pr_conv" else src] = functools.partial(
        GenWrapper, kind
    )


class Backend:
    """
    Topwrap Pulp Platform backend

    This backend generates components from pulpplatform/axi and creates output readable by topwrap
    It requires somewhat large number of external commands due to how topwrap operates
    See .ci.yml and tests/test_topwrapintegration.py to see what is necessary to fully build existing example

    It contains 3 internal methods:
        validate           - checks whether interconnect passed to it can be generated
        map_components     - creates mapping from internal abstract component to real modules
        generate_hierarchy - generate real modules and create final topwrap hierarchy file
    """

    #: schema of the parameters this backend adds, next to this file
    SCHEMA_EXTENSION = "topwrap_pulpplatform.schema.yml"

    def __init__(self):
        self.parse_global = {}
        # crossbar parameters, also accepted in `default`
        self.parse_crossbar = {
            "xbar_latency": self._parse_str,
            "xbar_max_manager_transactions": self._parse_positive_int,
            "xbar_max_subordinate_transactions": self._parse_positive_int,
            "xbar_fall_through": self._parse_bool,
        }
        self.parse_default = {
            "axi_max_reads": self._parse_positive_int
        } | self.parse_crossbar

        self.parse_connections = {"axi_max_reads": self._parse_positive_int}
        # connection parameters copied onto the port the connection starts at,
        # where the components reading them look for them
        self.port_connection_params = ["axi_max_reads"]

    def generate(self, outdir, prefix=None):
        """Convenience method for internal operation"""
        if not self.validate():
            return
        self.map_components(outdir)
        # the interconnect and crossbars are the only modules that differ between interconnects
        if prefix:
            self.name = f"{prefix}_{self.name}"
            for comp in self.real_components:
                if isinstance(comp, PulpCrossbar):
                    comp.core = f"{prefix}_{comp.core}"
        self.generate_hierarchy(outdir)

    def validate(self):
        for name, component in self.components.items():
            supported = REGISTRY[component.kind]

            if component.kind == "pr_conv":
                conv = (
                    self.ports[component.srcports[0]].attributes["protocol"],
                    self.ports[component.dstports[0]].attributes["protocol"],
                )
                if conv not in supported:
                    self.errors.append(
                        f"ERROR: protocol converter '{name}' generated from protocol '{conv[0]}' to '{conv[1]}', supported conversions are: "
                        + ", ".join(f"'{src}' to '{dst}'" for src, dst in supported)
                    )
                    return False
                continue

            for portname in component.srcports + component.dstports:
                protocol = self.ports[portname].attributes["protocol"]

                if protocol not in supported:
                    self.errors.append(
                        f"ERROR: component '{name}' generated with port '{portname}' of protocol '{protocol}', supported protocols are: "
                        + ", ".join(f"'{p}'" for p in supported)
                    )
                    return False

        return True

    def map_components(self, outdir):
        """
        Map components to their corresponding IP type

        Must be called after all internal processing is done and validate()
        """

        # populate defaults
        self.defaults["axi_max_reads"] = self.defaults.get("axi_max_reads", 1)

        self.real_components = []

        for name, component in self.components.items():
            protocol = self.ports[component.srcports[0]].attributes["protocol"]
            if component.kind == "pr_conv":
                protocol = (
                    protocol,
                    self.ports[component.dstports[0]].attributes["protocol"],
                )

            self.real_components.append(
                REGISTRY[component.kind][protocol](
                    name,
                    self.globals,
                    self.defaults,
                    component.address_map,
                    component.attributes,
                )
            )

            for portname in component.srcports + component.dstports:
                port = self.ports[portname]
                if port.attributes["role"] == "subordinate":
                    self.real_components[-1].srcports[portname] = port
                else:
                    self.real_components[-1].dstports[portname] = port

    def generate_hierarchy(self, outdir):
        """
        Generate verilog files and topwrap hierarchy so the final output can be generated

        Must be called after map_components()
        """

        os.makedirs(os.path.join(outdir, "interfaces", "interfaces"), exist_ok=True)

        with open("topwrap.yaml", "w") as file:
            yaml = ruamel.yaml.YAML(typ="safe")
            yaml.default_flow_style = False
            yaml.dump(
                {
                    "repositories": {
                        "repo": f"{os.path.join(outdir, 'modules')}",
                        # interface definitions get a repository of their own: `topwrap repo parse repo`
                        # saves all of `repo` and would add copies of them under other names (#102866)
                        "interfaces": f"{os.path.join(outdir, 'interfaces')}",
                    }
                },
                file,
            )

        global filelist
        filelist = []

        exists = {}
        # generate verilog files
        for comp in self.real_components:
            comp.generate_verilog(outdir, exists, self.errors, self.warns)

        # generate topwrap
        tree = {
            "name": self.name,
            "ips": {},
            "connections": {"ports": {}, "interfaces": {}},
            "external": {"ports": {"in": []}, "interfaces": {"in": [], "out": []}},
        }

        # external clocks
        tree_ports = tree["external"]["ports"]
        for clk in self.clocks:
            clk = clk.removeprefix("clk_")
            clk = clk.removeprefix("clk")

            if len(clk) > 0:
                tree_ports["in"].append(f"clk_{clk}_i")
                tree_ports["in"].append(f"rst_{clk}_ni")
            else:
                tree_ports["in"].append("clk_i")
                tree_ports["in"].append("rst_ni")

        # external ports (actually interfaces)
        tree_interfaces = tree["external"]["interfaces"]
        for name, port in self.ports.items():
            if port.parent is not None:
                continue

            if port.attributes["role"] == "subordinate":
                tree_interfaces["in"].append(name)
            else:
                tree_interfaces["out"].append(name)

        for comp in self.real_components:
            tree["ips"][comp.name] = {
                # relative to the design file, which topwrap resolves it against
                "file": f"{os.path.join('modules', 'cores', comp.core, 'module.yaml')}",
                "parameters": {},
            }

            tree["connections"]["interfaces"][comp.name] = {}
            tree["connections"]["ports"][comp.name] = {}

            comp.generate_hierarchy(
                ports=tree["connections"]["ports"][comp.name],
                params=tree["ips"][comp.name]["parameters"],
            )

        for portname, port in self.ports.items():
            for dest in port.edges:
                destname = dest.dest
                destport = self.ports[destname]

                # connections are only added between components
                if port.parent == destport.parent:
                    continue

                portcomp = self.components.get(port.parent)
                destcomp = self.components.get(destport.parent)

                # interfaces can only be defined from IPs
                # ensure we are not in external interface
                if port.parent is None:
                    core = tree["connections"]["interfaces"][destport.parent]

                    if destcomp.kind == "crossbar":
                        core[destname] = portname
                    else:
                        core["src"] = portname
                elif destport.parent is None:
                    core = tree["connections"]["interfaces"][port.parent]

                    if portcomp.kind == "crossbar":
                        core[portname] = destname
                    else:
                        core["dst"] = destname
                else:
                    core = tree["connections"]["interfaces"][port.parent]

                    if portcomp.kind == "crossbar" and destcomp.kind == "crossbar":
                        core[portname] = [destport.parent, destname]
                    elif portcomp.kind == "crossbar":
                        core[portname] = [destport.parent, "src"]
                    elif destcomp.kind == "crossbar":
                        core["dst"] = [destport.parent, destname]
                    else:
                        core["dst"] = [destport.parent, "src"]

        with open(os.path.join(outdir, f"{self.name}.yml"), "w") as file:
            yaml = ruamel.yaml.YAML(typ="safe")
            yaml.default_flow_style = False
            yaml.dump(tree, file)

        with open(os.path.join(outdir, f"{self.name}.f"), "w") as fl:
            for file in filelist:
                fl.write(file)
                fl.write("\n")
