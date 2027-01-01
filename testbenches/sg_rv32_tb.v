// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module tb;
 reg clk=0, rst=1;
 reg [31:0] insn_i=0, rdata_i=32'h80ff7f01;
 wire [31:0] pc_o,addr_o,wdata_o;
 wire [3:0] wstrb_o;
 wire read_o,trap_o;
 sg_rv32 dut(.*);
 always #5 clk=~clk;

 task step(input [31:0] insn, next_pc, input should_trap);
 begin
  @(negedge clk); rst=0; insn_i=insn;
  #1;
  if(should_trap && {read_o,wstrb_o}!==0)$fatal(1,"side effect on trap");
  if(!should_trap && insn[6:0]==3 && read_o!==1)$fatal(1,"load absent");
  @(posedge clk); #1;
  if({trap_o,pc_o}!=={should_trap,next_pc})
   $fatal(1,"insn=%h pc=%h trap=%b expected=%h",insn,pc_o,trap_o,next_pc);
 end endtask
 task check_reg(input [4:0] rd, input [31:0] value);
 begin
  if(dut.regs[rd]!==value)$fatal(1,"x%0d=%h expected=%h",rd,dut.regs[rd],value);
 end endtask
 task reset_core;
 begin
  @(negedge clk); rst=1;
  @(posedge clk); #1;
  if({pc_o,trap_o,read_o,wstrb_o}!==0)$fatal(1,"reset");
 end endtask
 task store_word(input [31:0] insn, addr, data, input [3:0] strobes);
 reg [31:0] old_pc;
 begin
  @(negedge clk); rst=0; insn_i=insn; old_pc=pc_o;
  #1;
  if({read_o,addr_o,wdata_o,wstrb_o}!=={1'b0,addr,data,strobes})$fatal(1,"store %h",insn);
  @(posedge clk); #1;
  if(trap_o!==0 || pc_o!==old_pc+4)$fatal(1,"store retirement");
 end endtask
 integer n;
 initial begin
  // Sum 5+4+3+2+1 with a backwards branch, then observe the bus.
  reset_core();
  step(32'h00500093,4,0); step(32'h00000113,8,0);
  for(n=5;n>0;n=n-1) begin
   step(32'h00110133,12,0);
   step(32'hfff08093,16,0);
   step(32'hfe009ce3,n==1 ? 20 : 8,0);
  end
  check_reg(2,15);
  store_word(32'h00202023,0,15,15);
  store_word(32'h002000a3,1,32'hf00,2);
  store_word(32'h00201123,2,32'hf0000,12);
  step(32'h00300183,36,0); check_reg(3,32'hffffff80);
  step(32'h00304203,40,0); check_reg(4,128);
  step(32'h00201283,44,0); check_reg(5,32'hffff80ff);
  step(32'h00205303,48,0); check_reg(6,32'h80ff);
  step(32'h00002383,52,0); check_reg(7,rdata_i);
  step(32'h4031d413,56,0); check_reg(8,32'hfffffff0);
  step(32'h00100013,60,0); // write x0 ignored
  step(32'h00100493,64,0); check_reg(9,1);
  step(32'h0080056f,72,0); check_reg(10,68);
  step(32'h001505e7,68,0); check_reg(11,76);
  step(32'h00202123,68,1); // misaligned SW
  step(32'h00202023,68,1); // sticky fault suppresses stores
  reset_core(); step(32'h00101083,0,1); // misaligned LH
  reset_core(); step(32'h0020006f,0,1); // misaligned JAL
  reset_core(); step(32'h02000033,0,1); // M extension absent
  reset_core(); step(32'h0000000f,4,0); step(32'h00100073,4,1);
  $display("RV32I benchmark: loop, memory lanes, links, x0, traps and reset");
  $display("PASS"); $finish;
 end
 initial begin #2000;$fatal(1,"timeout");end
endmodule
