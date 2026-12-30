# Raw reports; requires initialized OpenROAD with libraries/SDC/parasitics.
report_checks -path_delay max
report_checks -path_delay min
report_worst_slack -max
report_worst_slack -min
report_tns -max
report_tns -min
report_design_area
report_power
