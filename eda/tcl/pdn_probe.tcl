# Unverified EDA integration probe: trusted wrapper only.
foreach name {sg_net sg_corner sg_voltage sg_resistance sg_voltage_file} {
 if {![info exists $name]} {error "missing required parameter $name"}
}
if {![string is double -strict $sg_voltage] || $sg_voltage <= 0} {error "invalid voltage"}
if {![string is double -strict $sg_resistance] || $sg_resistance < 0} {error "invalid external resistance"}
check_power_grid -net $sg_net
set_pdnsim_net_voltage -net $sg_net -voltage $sg_voltage
set_pdnsim_source_settings -external_resistance $sg_resistance
analyze_power_grid -net $sg_net -corner $sg_corner -voltage_file $sg_voltage_file
