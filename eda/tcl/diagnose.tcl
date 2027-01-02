# SPDX-License-Identifier: MIT
# Diagnostic commands on a verified, isolated database.
source replay.tcl
puts "SG_ANNOTATION"
report_parasitic_annotation -report_unannotated
puts "SG_ELECTRICAL_LIMITS"
report_check_types -violators -max_slew -max_fanout -max_capacitance -digits 6
puts "SG_LIMITS_END"
