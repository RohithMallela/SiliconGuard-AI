`timescale 1ns/1ps
module tb;
 reg clk=0,rst=1,in_valid=0;reg [31:0] a=0,b=0;reg [3:0] op=0;
 wire out_valid,carry,overflow,zero;wire [31:0] result;
 sg_alu32 dut(.*);always #5 clk=~clk;
 task check(input [31:0] x,y,input [3:0] f,input [31:0] expected,input ec,ev);
 begin
  @(negedge clk);in_valid=1;a=x;b=y;op=f;
  @(negedge clk);in_valid=0;
  @(posedge clk);#1;
  if(out_valid!==1 || result!==expected || carry!==ec || overflow!==ev || zero!==(expected==0))$fatal(1,"ALU mismatch op=%d",f);
  @(posedge clk);#1;if(out_valid!==0)$fatal(1,"valid pipeline");
 end endtask
 initial begin
  @(negedge clk);rst=0;
  check(32'hffffffff,1,0,0,1,0);check(32'h7fffffff,1,0,32'h80000000,0,1);
  check(0,1,1,32'hffffffff,0,0);check(32'h80000000,1,1,32'h7fffffff,1,1);
  check(10,12,2,8,0,0);check(10,12,3,14,0,0);check(10,12,4,6,0,0);
  check(1,31,5,32'h80000000,0,0);check(32'h80000000,31,6,1,0,0);check(32'h80000000,31,7,32'hffffffff,0,0);
  check(32'hffffffff,1,8,1,0,0);check(32'hffffffff,1,9,0,0,0);check(1,2,15,0,0,0);
  $display("PASS");$finish;
 end
 initial begin #10000;$fatal(1,"timeout");end
endmodule
