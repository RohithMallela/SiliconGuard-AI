# SPDX-License-Identifier: MIT
# Diagnostic commands on a verified, isolated database.
source replay.tcl
puts "SG_ANNOTATION"
report_parasitic_annotation -report_unannotated
puts "SG_ELECTRICAL_LIMITS"
report_check_types -violators -max_slew -max_fanout -max_capacitance -digits 6
puts "SG_LIMITS_END"
# Compare the upstream unique-endpoint enumeration to a register-restricted query.
proc sg_path_summary {mode paths} {
    set count 0
    set worst {}
    foreach path $paths {
        set start [get_property $path startpoint]
        set end [get_property $path endpoint]
        set start_name [get_property $start full_name]
        set end_name [get_property $end full_name]
        if {[string match "reg_filter:*" $mode] ||
            ([string first "/" $start_name] >= 0 && [string first "/" $end_name] >= 0)} {
            incr count
            set slack [get_property $path slack]
            if {$worst eq {} || $slack < [lindex $worst 0]} {
                set worst [list $slack $start_name $end_name]
            }
        }
    }
    puts "SG_PATH_COVERAGE $mode $count $worst"
}
foreach mode {max min} {
    set ports_and_registers [find_timing_paths -unique_paths_to_endpoint -path_delay $mode -sort_by_slack -group_count 100000 -slack_max 1e30]
    sg_path_summary "upstream_like:$mode" $ports_and_registers
    set r2r [find_timing_paths -from [all_registers -clock_pins] -to [all_registers -data_pins] -unique_paths_to_endpoint -path_delay $mode -sort_by_slack -group_count 100000 -slack_max 1e30]
    sg_path_summary "reg_filter:$mode" $r2r
}

# Show actual connectivity of clock-balancing loads. A name alone grants no waiver.
set block [ord::get_db_block]
foreach inst [$block getInsts] {
    if {![string match "clkload*" [$inst getName]]} {continue}
    foreach term [$inst getITerms] {
        set mterm [$term getMTerm]
        if {[$mterm getIoType] ne "OUTPUT"} {continue}
        set net [$term getNet]
        if {$net eq "NULL" || $net eq ""} {
            puts "SG_CLOCK_LOAD [$inst getName]/[$mterm getName] DISCONNECTED"
        } else {
            puts "SG_CLOCK_LOAD [$inst getName]/[$mterm getName] [llength [$net getITerms]] [llength [$net getBTerms]]"
        }
    }
}
puts "SG_PATH_DIAGNOSTICS_END"
