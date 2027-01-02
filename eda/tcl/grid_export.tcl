# SPDX-License-Identifier: MIT
# Export a complete DC circuit under the same nominal excitation as PDNSim.
source replay.tcl
help write_pg_spice
foreach net {VPWR VGND} {
    set v [expr {$net eq "VPWR" ? 1.8 : 0.0}]
    check_power_grid -net $net
    set_pdnsim_net_voltage -net $net -voltage $v -corner tt_025C_1v80
    analyze_power_grid -net $net -corner tt_025C_1v80 -source_type BUMPS -voltage_file $net.csv
    write_pg_spice -net $net -corner tt_025C_1v80 -source_type BUMPS $net.sp
    if {![file exists $net.sp] || [file size $net.sp] == 0} {error "empty power grid export"}
    puts "SG_PDN_EXPORTED $net"
}
