# SPDX-License-Identifier: MIT
# Export a complete DC circuit under the same nominal excitation as PDNSim.
source replay.tcl
help write_pg_spice
set source_type $::env(SG_EXPORT_SOURCE)
if {$source_type ni {FULL BUMPS STRAPS}} {error "unrecognized source option"}
set nets {VPWR VGND}
set_pdnsim_net_voltage -net VPWR -voltage 1.8 -corner tt_025C_1v80
set_pdnsim_net_voltage -net VGND -voltage 0 -corner tt_025C_1v80
foreach net $nets {
    check_power_grid -net $net
    write_pg_spice -net $net -corner tt_025C_1v80 -source_type $source_type $net.$source_type.sp
    if {![file exists $net.$source_type.sp] || [file size $net.$source_type.sp] == 0} {error "empty power grid export"}
    puts "SG_PDN_EXPORTED $net"
}
