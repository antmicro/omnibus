# Copyright (c) 2026 Antmicro
# SPDX-License-Identifier: Apache-2.0

"""
Tier 2: accesses the interconnect has to refuse or survive. Accesses to addresses no
window covers are answered by the interconnect itself, so the response is exact and
nothing may reach a target. Window edges, exclusive accesses and malformed bursts
(FIXED/WRAP longer than 16 beats, malformed WRAP, INCR across a 4 KiB page) are checked
for the right response, and legal traffic has to work afterwards.
"""
import random

import cocotb
from cocotbext.axi import AxiResp, AxiLockType, AxiBurstType, AxiProt
from cocotb.triggers import with_timeout, Event, SimTimeoutError
from cocotbext.axi.axi_master import AxiWriteRespCmd
from harness.env import IcEnv

MAX_BURST_BEATS = 16
PAGE = 4096
TRANSACTIONS = 20  # per manager and direction, in mixed_legal_and_unmapped


def random_id(env, port, channel: str) -> int:
    """A random ID for `channel` ("aw" or "ar") of manager `port`."""
    return random.randrange(2 ** len(getattr(env.dut, f"{port.name}_{channel}id")))


def burst_in(lo: int, hi: int, nbytes: int, beats: int, position: str = "random"):
    """
    (address, beats, size) of a legal burst of at most `beats` beats inside [lo, hi) and
    within one 4 KiB page, at the start, at the end or anywhere in the range. A beat is
    `size` bytes: a bus word (`nbytes`), or less where the range is too small for one,
    so any non-empty range holds a burst. The range must not be empty.
    """
    assert hi > lo, f"empty range [{lo:#x}, {hi:#x})"
    size = nbytes
    while size > 1 and -(-lo // size) * size + size > hi:
        size //= 2
    first = -(-lo // size) * size
    words = (hi - first) // size
    beats = min(beats, words)
    index = {
        "first": 0,
        "last": words - beats,
        "random": random.randrange(words - beats + 1),
    }[position]
    address = first + index * size
    return address, min(beats, (PAGE - address % PAGE) // size), size


async def check_unmapped(env, port, address: int, beats: int, size: int, write: bool):
    """
    One access to an unmapped address: DECERR, and no memory changes. A manager entering
    crossbars of another protocol gets SLVERR on writes, pulp's axi_to_axi_lite merges
    the write responses of a burst into one with it.
    """
    manager = env.managers[port.name]
    length = beats * size
    log2_size = size.bit_length() - 1
    env.prime(address, length)
    kind = "write" if write else "read"
    if write:
        rsp = await env.op(
            manager.write(
                address,
                random.randbytes(length),
                awid=random_id(env, port, "aw"),
                size=log2_size,
            )
        )
    else:
        rsp = await env.op(
            manager.read(
                address,
                length,
                arid=random_id(env, port, "ar"),
                size=log2_size,
            )
        )
    expected = AxiResp.DECERR
    if write and env.model.protocol not in (None, port.protocol):
        expected = AxiResp.SLVERR
    assert rsp.resp == expected, (
        f"{port.name} {kind} of {beats} beats of {size} bytes at {address:#x}: "
        f"{rsp.resp!r}"
    )
    for name, mem in env.memories.items():
        assert mem.read(address, length) == env.tags(name, address, length), (
            f"{port.name} {kind} to unmapped {address:#x} changed {name}"
        )


@cocotb.test()
async def unmapped_access(dut):
    """
    Single reads and writes and bursts to every gap of the address map are answered
    with DECERR, and no memory changes. A gap smaller than a bus word is accessed with
    narrower beats, so every gap is tested. The specification has to leave a gap.
    """
    env = IcEnv(dut)
    await env.start()
    gaps = env.model.gaps()
    assert gaps, "the windows cover the whole address space: nothing is unmapped"

    for port in env.model.managers:
        for start, end in gaps:
            for beats in (1, MAX_BURST_BEATS):
                # a burst at the start and at the end of the gap, where a wrong window
                # edge shows, and one anywhere in it
                for position in ("first", "last", "random"):
                    burst = burst_in(start, end, port.data_width // 8, beats, position)
                    for write in (True, False):
                        await check_unmapped(env, port, *burst, write)

    env.finish()

@cocotb.test()
async def edge(dut):
    """
    The last byte of every window and the first byte after it get the response the
    address map gives: OKAY at the window that covers the address, where a write lands
    in that window's target and reads back, and DECERR where no window covers it. Where
    two windows touch, the byte after one is the first byte of the next.
    """
    env = IcEnv(dut)
    await env.start()

    for port in env.model.managers:
        manager = env.managers[port.name]
        for window in env.model.testable_windows(port.name):
            for address in (window.end - 1, window.end):
                hit = env.model.decode(port.name, address)
                if hit is None:
                    for write in (True, False):
                        await check_unmapped(env, port, address, 1, 1, write)
                    continue
                if hit.target in env.model.unsupported:
                    continue

                env.prime(address, 1)
                data = random.randbytes(1)
                wr = await env.op(
                    manager.write(address, data, awid=random_id(env, port, "aw"), size=0)
                )
                assert wr.resp == AxiResp.OKAY, (
                    f"{port.name} write at {address:#x}: {wr.resp!r}"
                )
                env.check_write(hit.target, address, data, address, 1)
                rd = await env.op(
                    manager.read(address, 1, arid=random_id(env, port, "ar"), size=0)
                )
                assert rd.resp == AxiResp.OKAY and rd.data == data, (
                    f"{port.name} read {rd.data.hex()} at {address:#x} ({rd.resp!r}), "
                    f"wrote {data.hex()}"
                )

    env.finish()

@cocotb.test(skip=True)
async def straddle(dut):
    """
    Tests whether INCR address starting inside address range but going outside is blocked

    NOTE: does not work due to pulp crossbar routing behavior
          the routing happens based on initial address rather than per W-beat 
          so if the address map does not cover full page, it is possible to access stuff outside of it 
    """
    #TODO: add check once the behavior of crossbar is fixed

@cocotb.test(skip=True)
async def not_in_source(dut):
    """
    Ensures that routing is blocked from ports not listed in address maps

    NOTE: does not work due to pulp crossbar generation script
          which requires same source list for all crossbars
    """
    env = IcEnv(dut)
    await env.start()

    #NOTE: this test currently always passes because FROM not covering all ports is invalid
    for port in env.model.managers:
        for window in env.model.windows:
            if port.name in window.sources or window.target in env.model.unsupported:
                continue
            manager = env.managers[port.name]

            base = window.base

            env.prime(base, PAGE)

            rsp = await env.op(
                manager.write(
                    base,
                    random.randbytes(1),
                    awid=random_id(env, port, "aw"),
                    size=1
                )
            )

            assert rsp.resp == AxiResp.DECERR

            rsp = await env.op(
                manager.read(
                    base,
                    1,
                    arid=random_id(env, port, "ar"),
                    size=1
                )
            )

            assert rsp.resp == AxiResp.DECERR

    env.finish()

@cocotb.test()
async def excl(dut):
    """
    Atomic operations are unsupported
    so this test checks whether perations properly return OKAY instead of EXOKAY

    See AMBA AXI specification, A7.3.2
    """
    env = IcEnv(dut)
    await env.start()

    for port in env.model.managers:
        for window in env.model.testable_windows(port.name):
            manager = env.managers[port.name]
            base = window.base

            env.prime(base, PAGE)

            rsp = await env.op(
                manager.write(
                    base,
                    random.randbytes(1),
                    awid=random_id(env, port, "aw"),
                    size=1,
                    lock=AxiLockType.EXCLUSIVE
                )
            )

            assert AxiResp.OKAY == rsp.resp

            rsp = await env.op(
                manager.read(
                    base,
                    1,
                    arid=random_id(env, port, "ar"),
                    size=1,
                    lock=AxiLockType.EXCLUSIVE
                )
            )

            assert AxiResp.OKAY == rsp.resp

    env.finish()

@cocotb.test()
async def mixed_legal_and_unmapped(dut):
    """
    Every manager reads and writes at the same time, each access going to a random legal
    or unmapped address: the legal ones are answered OKAY with the right data, the
    unmapped ones DECERR, in whatever order the responses come back.
    Every reader and writer issues both kinds of access, in random order. Reads use the
    lower half of a window, which nothing writes; every manager writes only to its own
    part of the upper half.
    """
    env = IcEnv(dut)
    await env.start()
    managers = env.model.managers

    async def traffic(port, write: bool, legal: list, unmapped: list):
        manager = env.managers[port.name]
        nbytes = port.data_width // 8
        # both kinds at least once, the rest random, in random order
        kinds = [legal, unmapped]
        kinds += random.choices(kinds, k=TRANSACTIONS - len(kinds))
        random.shuffle(kinds)

        for ranges in kinds:
            lo, hi, target = random.choice(ranges)
            address, beats, size = burst_in(
                lo, hi, nbytes, random.randint(1, MAX_BURST_BEATS)
            )
            if target is None:
                await check_unmapped(env, port, address, beats, size, write)
                continue

            length = beats * size
            log2_size = size.bit_length() - 1
            env.prime(address, length)
            if write:
                data = random.randbytes(length)
                wr = await env.op(manager.write(address, data, size=log2_size))
                assert wr.resp == AxiResp.OKAY, (
                    f"{port.name} write at {address:#x}: {wr.resp!r}"
                )
                env.check_write(target, address, data, address, length)
            else:
                rd = await env.op(manager.read(address, length, size=log2_size))
                assert rd.resp == AxiResp.OKAY, (
                    f"{port.name} read at {address:#x}: {rd.resp!r}"
                )
                assert rd.data == env.tags(target, address, length), (
                    f"{port.name} read {rd.data.hex()} at {address:#x}, not "
                    f"{target}'s contents"
                )

    tasks = []
    for port in managers:
        for write in (True, False):
            legal = []
            for window in env.model.testable_windows(port.name):
                half = window.size // 2
                if write:
                    share = half // len(managers)
                    lo = window.base + half + managers.index(port) * share
                    hi = lo + share
                else:
                    lo, hi = window.base, window.base + half
                if hi > lo:
                    legal.append((lo, hi, window.target))
            unmapped = [(start, end, None) for start, end in env.model.gaps()]
            direction = "write" if write else "read"
            assert legal and unmapped, (
                f"{port.name} {direction}: needs a legal and an unmapped range to mix, "
                f"has {len(legal)} and {len(unmapped)}"
            )
            tasks.append(cocotb.start_soon(traffic(port, write, legal, unmapped)))
    for task in tasks:
        await task

    env.finish()

@cocotb.test()
async def length_too_high(dut):
    """
    Checks whether providing too big length (>16) for FIXED and WRAP do not break the interconnect

    See AMBA AXI Specification A4.1.2
    """
    env = IcEnv(dut, ignore_runtime_checks=True)
    await env.start()

    for port in env.model.managers:
        manager = env.managers[port.name]
        for window in env.model.testable_windows(port.name):
            if window.size < 32:
                continue
            base = window.base

            for burst_type, name in [(AxiBurstType.FIXED, "fixed"), (AxiBurstType.WRAP, "wrap")]:
                # splitting into single beats, e.g. towards AXI4-Lite, takes ~4.5 us through a CDC
                length = 32
                size = 0
                try:
                    rsp = await with_timeout(manager.write(
                        base,
                        random.randbytes(length),
                        awid=random_id(env, port, "aw"),
                        size=size,
                        burst=burst_type
                    ), 20, "us")
                except SimTimeoutError:
                    raise AssertionError(f"burst type {name} hung at write")

                try:
                    rsp = await with_timeout(manager.read(
                        base,
                        length,
                        arid=random_id(env, port, "ar"),
                        size=size,
                        burst=burst_type
                    ), 20, "us")
                except SimTimeoutError:
                    raise AssertionError(f"burst type {name} hung at read")

                #see whether valid accesses still work
                rsp = await manager.write(
                    base,
                    random.randbytes(length),
                    awid=random_id(env, port, "aw"),
                    size=1)
                assert rsp.resp == AxiResp.OKAY

                rsp = await manager.read(
                    base,
                    length,
                    arid=random_id(env, port, "ar"),
                    size=1)
                assert rsp.resp == AxiResp.OKAY

    env.finish()

@cocotb.test()
async def wrap_malformed(dut):
    """
    Checks whether providing malformed WRAP does not break the interconnect
    - address unaligned to size 
    - length not one of [2, 4, 8, 16]

    See AMBA AXI Specification A4.1.4
    """
    env = IcEnv(dut, ignore_runtime_checks=True)
    await env.start()

    for port in env.model.managers:
        manager = env.managers[port.name]
        for window in env.model.testable_windows(port.name):
            base = window.base
            if base % PAGE != 0 or window.size < 32:
                continue

            size = 2
            for offset, length in [(1, 16), (0, 12)]:
                try:
                    rsp = await with_timeout(manager.write(
                        base + offset,
                        random.randbytes(length),
                        awid=random_id(env, port, "aw"),
                        size=size,
                        burst=AxiBurstType.WRAP
                    ), 1, "us")

                    rsp = await with_timeout(manager.read(
                        base + offset,
                        length,
                        arid=random_id(env, port, "ar"),
                        size=size,
                        burst=AxiBurstType.WRAP
                    ), 1, "us")
                except SimTimeoutError:
                    raise AssertionError(f"WRAP burst with offset={offset} length={length} timeout")

                rsp = await manager.write(
                    base+offset,
                    random.randbytes(length),
                    awid=random_id(env, port, "aw"),
                    size=size)
                assert rsp.resp == AxiResp.OKAY

                rsp = await manager.read(
                    base+offset,
                    length,
                    arid=random_id(env, port, "ar"),
                    size=size)
                assert rsp.resp == AxiResp.OKAY

    env.finish()

async def aw_send(manager, address, length, size, awid):
    write_if = manager.write_if

    aw = write_if.aw_channel._transaction_obj()
    aw.awid     = awid
    aw.awaddr   = address
    aw.awlen    = length - 1
    aw.awsize   = size
    aw.awburst  = AxiBurstType.INCR
    aw.awlock   = AxiLockType.NORMAL
    aw.awcache  = 0b0011
    aw.awprot   = AxiProt.NONSECURE
    aw.awqos    = 0
    aw.awregion = 0
    aw.awuser   = 0

    write_if.active_id[awid] += 1
    await write_if.aw_channel.send(aw)

    done = Event()
    write_if.in_flight_operations += 1
    write_if.tag_context_manager.start_cmd(
        awid, AxiWriteRespCmd(address, length, size, length, AxiProt.NONSECURE, [1], done))
    return done


async def w_send(manager, data, strb, wlast):
    write_if = manager.write_if

    w = write_if.w_channel._transaction_obj()
    w.wdata = data
    w.wstrb = strb
    w.wlast = wlast
    w.wuser = 0

    await write_if.w_channel.send(w)


@cocotb.test()
async def incr_boundary(dut):
    """
    Checks whether INCR over the page boundary does not break the interconnect

    See AMBA AXI Specification A4.1.2
    """
    env = IcEnv(dut, ignore_runtime_checks=True)
    await env.start()

    for port in env.model.managers:
        manager = env.managers[port.name]
        for window in env.model.testable_windows(port.name):
            addr = (window.base // PAGE + 1) * PAGE - 4
            length = 8

            if addr + length > window.end:
                continue

            awid = random_id(env, port, "aw")
            arid = random_id(env, port, "ar")

            #raw drivers used because manager.write() splits accesses by boundary

            done = await with_timeout(aw_send(
                manager,
                addr,
                length,
                0,
                awid), 1, "us")

            nbytes = port.data_width // 8
            for ii in range(length):
                lane = (addr + ii) % nbytes
                await with_timeout(w_send(manager,
                    ii << (8 * lane),
                    1 << lane,
                    int(ii == length - 1)
                ), 1, "us")

            await with_timeout(done.wait(), 2, "us")

            rsp = await manager.read(
                addr + 3,
                1,
                arid,
                size=0)

            assert rsp.resp == AxiResp.OKAY
            assert int.from_bytes(rsp.data) == 3

            rsp = await manager.read(
                addr + 4,
                1,
                arid,
                size=0)

            assert rsp.resp == AxiResp.OKAY
            assert int.from_bytes(rsp.data) == 4

    env.finish()
