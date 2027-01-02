# SPDX-License-Identifier: MIT
# Fixed topology repair for verified standard-cell clock fanout.
read_liberty $::env(PDK_ROOT)/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib
read_db $::env(SG_CTS_ODB)
set db [ord::get_db]
set block [ord::get_db_block]
set master [$db findMaster sky130_fd_sc_hd__clkbuf_1]
if {$master eq "NULL" || $master eq ""} {error "clock buffer master unavailable"}
set operations {}
foreach net [$block getNets] {
    if {[$net getSigType] ne "CLOCK" || [llength [$net getBTerms]] != 0} {continue}
    set driver {}
    set sinks {}
    set unexpected 0
    foreach term [$net getITerms] {
        set pin [$term getMTerm]
        switch [$pin getIoType] {
            OUTPUT {lappend driver $term}
            INPUT {lappend sinks [list "[[$term getInst] getName]/[$pin getName]" $term]}
            default {set unexpected 1}
        }
    }
    set fanout [llength $sinks]
    if {$fanout <= 10 || $fanout > 19 || $unexpected || [llength $driver] != 1} {continue}
    set driver_inst [[lindex $driver 0] getInst]
    if {![string match "clkbuf_*" [$driver_inst getName]]} {continue}
    # A new buffer counts as one load. Move enough leaves that both branches
    # meet the original limit of ten, even at 19 sinks.
    set move [expr {$fanout - 9}]
    set selected [lrange [lsort -dictionary -index 0 $sinks] end-[expr {$move-1}] end]
    lappend operations [list [$net getName] $net $driver_inst $selected $fanout]
}
if {[llength $operations] < 1 || [llength $operations] > 16} {error "unexpected number of eligible clock nets"}
set i 0
foreach operation [lsort -dictionary -index 0 $operations] {
    lassign $operation name parent driver leaves count
    incr i
    set instname sg_clock_repair_$i
    if {[$block findInst $instname] ni {NULL {}} || [$block findNet $instname] ni {NULL {}}} {
        error "physical repair name collides"
    }
    set instance [odb::dbInst_create $block $master $instname]
    set branch [odb::dbNet_create $block $instname]
    $branch setSigType CLOCK
    set input [$instance findITerm A]
    set output [$instance findITerm X]
    $input connect $parent
    $output connect $branch
    set xsum 0
    set ysum 0
    foreach selected $leaves {
        lassign $selected pin term
        lassign [[$term getInst] getLocation] x y
        incr xsum $x
        incr ysum $y
        $term disconnect
        $term connect $branch
    }
    set moved [llength $leaves]
    $instance setLocation [expr {$xsum / $moved}] [expr {$ysum / $moved}]
    $instance setPlacementStatus PLACED
    # A freshly inserted standard cell has power and ground ports as well.
    foreach {rail pin} {VPWR VPWR VGND VGND VPWR VPB VGND VNB} {
        set terminal [$instance findITerm $pin]
        if {$terminal ni {NULL {}}} {$terminal connect [$block findNet $rail]}
    }
    puts "SG_SPLIT $name before=$count upstream=[expr {$count-$moved+1}] downstream=$moved"
}
detailed_placement
check_placement -verbose
write_db repaired.odb
write_def repaired.def
write_verilog repaired.nl.v
write_verilog -include_pwr_gnd repaired.pnl.v
puts "SG_SPLIT_END"
