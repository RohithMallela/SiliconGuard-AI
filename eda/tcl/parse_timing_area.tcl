# SPDX-License-Identifier: MIT
# Normalized TSV, not arbitrary OpenSTA logs.
if {$argc != 2} {puts stderr "usage: parse_timing_area.tcl INPUT OUTPUT"; exit 2}
lassign $argv input output
set required {setup_ws_ns hold_ws_ns cell_area_um2}
set values [dict create]
if {[catch {
 set f [open $input r]
 try {set data [read $f]} finally {close $f}
 foreach line [split [string trimright $data "\r\n"] "\n"] {
  set fields [split [string trimright $line "\r"] "\t"]
  if {[llength $fields] != 2} {error "malformed row"}
  lassign $fields key value
  if {$key ni $required || [dict exists $values $key]} {error "unknown or duplicate metric: $key"}
  if {![regexp {^[+-]?([0-9]+(\.[0-9]*)?|\.[0-9]+)([eE][+-]?[0-9]+)?$} $value]} {error "invalid number: $key"}
  set n [expr {double($value)}]
  if {abs($n) == Inf || ($key eq "cell_area_um2" && $n <= 0)} {error "invalid range: $key"}
  dict set values $key $n
 }
 foreach key $required {if {![dict exists $values $key]} {error "missing metric: $key"}}
 set f [open $output {WRONLY CREAT EXCL}]
 try {puts $f "metric,value";foreach key $required {puts $f "$key,[dict get $values $key]"}} finally {close $f}
} msg]} {puts stderr $msg;exit 1}
