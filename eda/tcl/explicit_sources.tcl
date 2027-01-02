# SPDX-License-Identifier: MIT
# Use geometrically valid source locations selected from the actual upper-metal PDN.
source replay.tcl
set pattern $::env(SG_SOURCE_PATTERN)
if {$pattern ni {west east balanced middle}} {error "unknown fixed source pattern"}
set block [ord::get_db_block]
set dbu [$block getDbUnitsPerMicron]

foreach name {VPWR VGND} {
    set net [$block findNet $name]
    if {$net eq "NULL" || $net eq ""} {error "missing power net $name"}
    set best_layer 0
    set sites {}
    foreach wire [$net getSWires] {
        foreach box [$wire getWires] {
            if {[$box isVia]} {continue}
            set layer [$box getTechLayer]
            set level [$layer getRoutingLevel]
            if {$level < 1 || $level < $best_layer} {continue}
            if {$level > $best_layer} {
                set sites {}
                set best_layer $level
            }
            set x [expr {([$box xMin] + [$box xMax]) / (2.0*$dbu)}]
            set y [expr {([$box yMin] + [$box yMax]) / (2.0*$dbu)}]
            set span [expr {min([$box xMax]-[$box xMin], [$box yMax]-[$box yMin]) / double($dbu)}]
            if {$span > 0} {lappend sites [list $x $y [expr {min($span, 2.0)}]]}
        }
    }
    set sites [lsort -real -unique -index 0 $sites]
    if {[llength $sites] < 3} {error "insufficient distinct upper-metal source positions $name"}
    switch $pattern {
        west {set chosen [list [lindex $sites 0]]}
        east {set chosen [list [lindex $sites end]]}
        balanced {set chosen [list [lindex $sites 0] [lindex $sites end]]}
        middle {set chosen [list [lindex $sites [expr {[llength $sites]/2}]]]}
    }
    set voltage [expr {$name eq "VPWR" ? 1.8 : 0.0}]
    set path $name.vsrc
    set stream [open $path {WRONLY CREAT EXCL}]
    foreach site $chosen {
        puts $stream [join [linsert $site end $voltage] ","]
    }
    close $stream
    puts "SG_EXPLICIT_SOURCE $name $pattern level=$best_layer sites=$chosen"
    check_power_grid -net $name
    set_pdnsim_net_voltage -net $name -voltage $voltage -corner tt_025C_1v80
    analyze_power_grid -net $name -corner tt_025C_1v80 -vsrc $path -voltage_file $name.csv
}
puts "SG_EXPLICIT_END"
