# Interconnect Specification
The input depends on frontend used.
Below are the specifications for available frontends.

## YAML Syntax Specification

Full examples are provided at the bottom of this file and in [examples](examples.md).

The current version of the specification is `1.0`. 

### Top Level Fields
:::{list-table}
:Top Level Fields:
* - **Field Name**
  - **Required**
  - **Description**
  - **Default**
* - `desc_version`
  - yes
  - version of specification used
  - \-
* - `name`
  - no
  - interconnect name
  - `interconnect`
* - `version`
  - no
  - interconnect version
  - `0`
:::

### Top Level Sections
These sections are explained in detail in their own subsections of this document.

:::{list-table}
:Top Level Sections:
* - **Field Name**
  - **Required**
  - **Description**
* - `global`
  - no
  - interconnect configuration options
* - `default`
  - no
  - default options for parameters
* - `clocks`
  - no
  - clocks used in the interconnect
* - `ports`
  - yes
  - interconnect ports
* - `crossbars`
  - no\*
  - crossbars used 
* - `connections`
  - no\*
  - connections between ports and crossbars
* - `address_map`
  - yes
  - determines which addresses lead to what port
:::
\*`crossbars` and `connections` must either both be defined or both be left for inference

### Global
Global parameters for configuring global interconnect behavior.

None of the fields are required.
If they are unspecified, they are set to default value.   
If the `global` field is empty, it is valid to omit it completely.

:::{list-table}
* - **Field Name**
  - **Description**
  - **Allowed Values**
  - **Default**
* - `addr_width`
  - address width, used in address map and by the components
  - any positive integer
  - `32`
:::

### Default 
Default parameters specify the default value for various fields used throughout the specification.  

None of the fields are required; if they are unspecified, they are unset.  
If the `default` field is empty, it is valid to omit it completely.
For the allowed set of values, see the corresponding fields in other sections.

:::{list-table}
* - **Field Name**
  - **Description**
* - `data_width`
  - data width of interconnect ports
* - `clock`
  - clock name to be used by components and ports
* - `frequency`
  - frequency to be used by clocks
* - `protocol`
  - bus protocol of interconnect ports, and of all crossbars: ports of other protocols get protocol converters.
    When unset, each crossbar takes the protocol of the first port reaching it: the nearest one, the first declared one if several are equally near.
    Ports of other protocols reaching it get protocol converters, so declaring an AXI4-Lite port first turns a crossbar of otherwise AXI4 ports into an AXI4-Lite one.
    Interconnect manager ports reach no crossbar, as their connections are protocol barriers by default (see [Connections](#connections)).
    The `topwrap_pulpplatform` backend supports only AXI4 and AXI4-Lite crossbars, so a crossbar first reached by an APB3 or AHB3 port is an error.
:::

#### Backend Specific
##### Pulp Platform Axi
Accepted only with the `topwrap_pulpplatform` backend (the default), which defines them in `omnibus/backend/topwrap_pulpplatform.schema.yml`.
Other backends report them as unknown with a warning.

:::{list-table}
* - **Field Name**
  - **Description**
* - `axi_max_reads`
  - max number of outstanding reads of data width and ID width converters
* - `xbar_latency`
  - spill registers of the crossbars, see [Crossbars](#crossbars)
* - `xbar_max_manager_transactions`
  - transactions in flight per manager of the crossbars, see [Crossbars](#crossbars)
* - `xbar_max_subordinate_transactions`
  - transactions in flight per subordinate of the crossbars, see [Crossbars](#crossbars)
* - `xbar_fall_through`
  - fall-through FIFOs in the crossbars, see [Crossbars](#crossbars)
:::

### Clocks
Specifies clocks and their frequencies.
Each clock implies a reset domain. 

Each clock is defined as:
```yaml
name:
    frequency: ...
```
where `name` has to be a unique clock identifier.
`frequency` can be omitted, in which case it is taken from [Defaults](#Defaults), or set to `n/a` if not available.
Valid values for `frequency` are positive numbers in Hz (e.g. `100e6`), or strings made of an optional positive integer and an optional suffix `Hz`, `k`, `kHz`, `M`, `MHz`, `G` or `GHz`, which scales the value accordingly (e.g. `"100MHz"`, `"25k"`), or `n/a`. Strings can't hold fractions or exponents: write `"2500kHz"` or `2.5e6` rather than `"2.5MHz"`.

When omitted, one clock with the name `clk` and a default frequency is created.

### Ports
Interconnect ports.

Each port has to have a unique name.  

:::{list-table}
:Port parameters:
* - **Field Name**
  - **Optional**
  - **Allowed Values**
  - **Description**
* - `role`
  - no
  - 'subordinate' or 'manager'
  - determines port role from the perspective of interconnect
* - `data_width`
  - yes\*
  - any positive integer
  - \-
* - `clock`
  - yes\*
  - any valid clock name, see [Clocks](#Clocks)
  - clock domain of the port
* - `protocol`
  - yes\*
  - one of `axi`, `axilite`, `apb`, `ahb`
  - bus protocol to be used
* - `group`
  - yes
  - any valid name
  - group for muxed buses, NOT SUPPORTED YET
:::
\* optional only if default exists, see [Defaults](#Defaults)

### Crossbars
Interconnect crossbars.

Each crossbar has to have a unique name. 
If a crossbar's clock is not specified and no default exists, then the clock will be inferred from the design.

:::{list-table}
:Crossbar parameters:
* - **Field Name**
  - **Optional**
  - **Allowed Values**
  - **Description**
* - `clock`
  - yes
  - any valid clock name, see [Clocks](#Clocks)
  - clock domain of the crossbar
* - `ports`
  - no
  - see below
  - ports of the crossbar
:::

Each port is defined as:
```yaml
name:
    role: ...
```
where `name` has to be unique to the crossbar, while `role` takes either `subordinate` or `manager` as arguments.
They specify whether the port is a subordinate or a manager with respect to the crossbar.

#### Backend specific parameters
##### Pulp Platform Axi
Accepted only with the `topwrap_pulpplatform` backend (the default), which defines them in `omnibus/backend/topwrap_pulpplatform.schema.yml`.
Other backends report them as unknown fields, with an error.
Each one is taken from the crossbar, then from [Default](#default), then the default below applies.

:::{list-table}
* - **Field Name**
  - **Allowed Values**
  - **Default**
  - **Description**
* - `xbar_latency`
  - `none`, `sub_ax`, `mgr_ax`, `all_ax`, `sub_ports`, `mgr_ports`, `all_ports`
  - `all_ax`
  - spill registers on the address channels (`ax`) or on all channels (`ports`) of the crossbar's subordinate (`sub`), manager (`mgr`) or all ports. Each register adds a clock cycle of latency
* - `xbar_max_manager_transactions`
  - any positive integer
  - `10`
  - transactions each manager connected to the crossbar can have in flight
* - `xbar_max_subordinate_transactions`
  - any positive integer
  - `6`
  - transactions each subordinate connected to the crossbar can have in flight
* - `xbar_fall_through`
  - `true` or `false`
  - `false`
  - fall-through mode of the FIFOs routing responses and write data, so write data does not wait a cycle after its address. Lengthens the combinational paths through the crossbar
:::

`none` with one transaction each gives the smallest crossbar, which suits managers that issue one request at a time.
Adding `xbar_fall_through` saves a cycle on every write of subordinates that wait for the address and write data together.

The crossbars field can be omitted.
In such case:
- `connections` field must also be omitted
- one all-to-all crossbar is generated

### Connections
Interconnect connections between ports and crossbars.
If the `crossbars` field is omitted, this field must be omitted too; otherwise, it must be specified.

Each connection is specified as `porta -> portb` in the direction of interconnect subordinate ports to interconnect manager ports (device manager to device subordinate).
If a port is a top level port (from `ports` field), its name is taken as is, e.g. `cpu`.
If a port is a crossbar port, its name is "crossbar.port", e.g. `main.cpu`.  

:::{list-table}
:Connection Parameters:
* - **Field Name**
  - **Optional**
  - **Allowed Values**
  - **Default**
  - **Description**
* - `registers`
  - yes
  - any nonnegative integer
  - `0`
  - number of skid buffers NOT SUPPORTED YET
* - `cdc`
  - yes
  - `True` or `False`
  - `False`
  - whether to treat this connection as clock barier 
* - `data_width`
  - yes
  - any positive integer
  - `False`
  - sets data width of this connection
* - `protocol`
  - yes
  - `True` or `False`
  - `True` on connections to interconnect manager ports, otherwise `False`
  - whether to treat this connection as protocol propagation barrier
:::

#### Backend specific parameters
##### Pulp Platform Axi
Accepted only with the `topwrap_pulpplatform` backend (the default), which defines them in `omnibus/backend/topwrap_pulpplatform.schema.yml`.
Other backends report them as unknown, with a warning.

:::{list-table}
* - **Field Name**
  - **Optional**
  - **Allowed Values**
  - **Default**
  - **Description**
* - `axi_max_reads`
  - yes
  - any positive integer
  - value from [Defaults](#Defaults) if exists, otherwise `1`
  - max number of outstanding reads of data width and ID width converters on this connection
:::

### Address Map
Address map inside an interconnect. 
It is specified as a set of entries.
Each entry is identified by a unique name.

:::{list-table}
:Address Map Entry Parameters:
* - **Field Name**
  - **Optional**
  - **Allowed Values**
  - **Default**
  - **Description**
* - `from`
  - yes
  - single port or list of ports
  - all ports
  - source ports for which address map applies NOT SUPPORTED YET
* - `to`
  - no
  - single port
  - \-
  - destination port for which address map applies
* - `base`
  - no
  - any valid nonnegative integer
  - \-
  - base address of address map
* - `size`
  - no
  - any valid nonnegative integer
  - \-
  - size of address map entry
:::

### Full File

```yaml
desc_version: 1.0

name: Interconnect
version: 0.1

#addr width defaults to 32

default:
    data_width: 64
    clock: clka
    frequency: 10MHz
    protocol: AXI4
    axi_max_reads: 1

clocks:
    clka:
        frequency: 10GHz
    clkb:
        frequency: 10e6
    clkc:
        #frequency taken from default

ports:
    porta:
        role: "subordinate"
        #other parameters are taken from their default value
    portb:
        protocol: AXI4Lite
        role: "manager"
        clock: clkb
        data_width: 32

crossbars:
    main:
        #clock taken from default
        porta:
            role: "subordinate"
        portb:
            role: "manager"

connections:
    "porta -> main.porta":
        registers: 1
        axi_max_reads: 2 #overwrites default
        #does NOT have "protocol: True"
    "main.portb -> portb":
        cdc: True 
        #also has "protocol: True", can be overwritten with "protocol: False"


address_map:
    "portb":
        to: portb
        base: 0x0000
        size: 0xFFFF
```
