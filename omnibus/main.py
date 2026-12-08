# Copyright (c) 2026 Antmicro
# SPDX-License-Identifier: Apache-2.0

import argparse
import os
import subprocess

from .interconnect import InterconnectBuilder


def print_lines(l):
    for line in l:
        print(line)


def main():
    argsparser = argparse.ArgumentParser(prog="omnibus")
    argsparser.add_argument("file")
    argsparser.add_argument(
        "-o",
        "--output",
        default="./out",
        help="specifies output directory",
    )
    argsparser.add_argument(
        "--graph",
        action="store_true",
        help="produce graph as an output in output directory with name of the interconnect",
    )
    argsparser.add_argument(
        "-g",
        "--graphview",
        action="store_true",
        help="like --graph but automatically displays the result in browser",
    )
    argsparser.add_argument(
        "-d",
        "--debug",
        help="specify at what stage to stop execution and output debug info",
        choices=["parse", "elements", "graph"],
    )
    argsparser.add_argument(
        "-c",
        "--colorby",
        default="",
        help="specify what parameter to color by in a graph",
        choices=["clock", "protocol", "role", "data_width", "id_width"],
    )
    argsparser.add_argument(
        "--colorscheme",
        default="paired12",
        help="specify graphviz colorscheme",
    )
    argsparser.add_argument(
        "--fulldisplay",
        action="store_true",
        help="if specified, provides full port names in the graph output, otherwise shortens them for readability",
    )
    argsparser.add_argument(
        "--verilog",
        action="store_true",
        help="also run Topwrap to generate the interconnect's SystemVerilog in the build directory",
    )
    argsparser.add_argument(
        "-b",
        "--build-dir",
        default="./build",
        help="specifies Topwrap build directory, used with --verilog",
    )
    argsparser.add_argument(
        "--prefix",
        help="prefix added to the names of the generated interconnect and crossbar modules",
    )
    argsparser.add_argument(
        "--continueonerror",
        action="store_true",
        help="if specified, does not fail on invalid interconnect, primarily useful for inspecting invalid structure with graphviz",
    )

    args = argsparser.parse_args()

    os.makedirs(f"{args.output}/src", exist_ok=True)
    os.makedirs(f"{args.output}/modules", exist_ok=True)

    canfail = not args.continueonerror

    if args.debug == "graph":
        ic = InterconnectBuilder(backend="graphviz")
        if 0 != ic.read_yaml(args.file):
            print_lines(ic.warns)
            print_lines(ic.errors)
            if canfail:
                return 1

        ic.generate(outdir=args.output, view=False, display_full_name=True)
        return 0

    if args.graphview:
        args.graph = args.graphview

    if args.graph:
        ic = InterconnectBuilder(backend="graphviz")
        if 0 != ic.read_yaml(args.file):
            print_lines(ic.warns)
            print_lines(ic.errors)
            if canfail:
                return 1

        ic.process()
        print_lines(ic.warns)
        print_lines(ic.errors)
        if len(ic.errors) > 0 and canfail:
            return 2
        ic.generate(
            outdir=args.output,
            view=bool(args.graphview),
            color_by=args.colorby,
            color_scheme=args.colorscheme,
            display_full_name=args.fulldisplay,
        )
        return 0

    ic = InterconnectBuilder()
    if 0 != ic.read_yaml(args.file):
        print_lines(ic.warns)
        print_lines(ic.errors)
        if canfail:
            return 1

    if args.debug:
        if args.debug == "parse":
            ic._print_spec()
            return 0

        ic.find_routing_paths()
        ic.propagate_parameters()
        print_lines(ic.warns)
        print_lines(ic.errors)

        if args.debug == "elements":
            ic._print_elements()
            return 0

        return 0

    ic.process()
    print_lines(ic.warns)
    print_lines(ic.errors)
    if len(ic.errors) > 0 and canfail:
        return 2

    ic.warns = []
    ic.errors = []

    ic.generate(args.output, args.prefix)
    print_lines(ic.warns)
    print_lines(ic.errors)
    if len(ic.errors) > 0 and canfail:
        return 3

    if args.verilog:
        for cmd in (
            [
                "topwrap",
                "repo",
                "parse",
                "repo",
                f"{args.output}/src",
                "-I",
                "-e",
                "overwrite",
                # the pulp sources the generated files include are not given to topwrap
                "--frontend-approach",
                "best-effort",
            ],
            [
                "topwrap",
                "generate",
                f"{args.output}/{ic.name}.yml",
                "--verilog",
                "--flatten-interfaces",
                "-t",
                args.build_dir,
            ],
        ):
            if subprocess.call(cmd) != 0:
                return 4

    return 0
