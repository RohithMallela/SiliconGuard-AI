# SPDX-License-Identifier: MIT
# Fixed OpenROAD driver. One fresh process per RC/PVT pair, no optimizer input.
set rc $::env(SG_RC)
set pvt $::env(SG_PVT)
set design $::env(SG_DESIGN)
if {$rc ni {min nom max} || $pvt ni {tt_025C_1v80 ff_n40C_1v95 ss_100C_1v60}
    || $design ni {sg_alu32 sg_mac sg_rv32}} {error "invalid replay request"}
set lib [file join $::env(PDK_ROOT) sky130A libs.ref sky130_fd_sc_hd lib sky130_fd_sc_hd__$pvt.lib]
puts "SG_REPLAY $design $rc $pvt"
if {$rc eq "nom" && $pvt eq "tt_025C_1v80"} {
    help report_checks
    help analyze_power_grid
    help set_pdnsim_net_voltage
    puts "PDNSIM_COMMANDS [info commands *pdnsim*]"
}
define_corners $pvt
read_liberty -corner $pvt $lib
read_db final/odb/$design.odb
read_sdc final/sdc/$design.sdc
if {[llength [all_clocks]] != 1} {error "one reference clock required"}
set_propagated_clock [all_clocks]
read_spef -corner $pvt final/spef/$rc/$design.$rc.spef
check_setup -verbose
report_units
report_parasitic_annotation
puts "SG_MAX"
report_checks -path_delay max -digits 6
report_worst_slack -max -digits 6
report_tns -digits 6
puts "SG_MIN"
report_checks -path_delay min -digits 6
report_worst_slack -min -digits 6
# This OpenSTA revision only reports total setup slack via report_tns.
# A nonnegative worst hold slack implies zero hold TNS. Otherwise fail.
report_checks -path_delay min -slack_max 0 -digits 6 -group_count 20
puts "SG_R2R"
foreach mode {max min} {
    report_checks -from [all_registers -clock_pins] -to [all_registers -data_pins] -path_delay $mode -digits 6
}
puts "SG_POWER"
report_power -digits 8
report_design_area
if {$rc eq "nom" && $pvt eq "tt_025C_1v80"} {
    help report_tns
    check_placement -verbose
    check_power_grid -net VPWR
    check_power_grid -net VGND
    if {[llength [info commands set_pdnsim_source_settings]]} {help set_pdnsim_source_settings}
    help analyze_power_grid
    help set_pdnsim_net_voltage
}
puts "SG_END"
