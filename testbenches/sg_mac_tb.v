`timescale 1ns/1ps
module tb;
 reg clk=0,rst=1,clear=0;reg [3:0] enable=0;reg [31:0] a=0,b=0;wire [127:0] accum;
 sg_mac dut(.*);always #5 clk=~clk;
 initial begin
  @(negedge clk);rst=0;enable=4'b0101;a=32'h027fff80;b=32'h030201ff;
  @(posedge clk);#1;if(accum[31:0]!==32'd128||accum[95:64]!==32'd254||accum[63:32]!==0||accum[127:96]!==0)$fatal(1,"lane math");
  @(posedge clk);#1;if(accum[31:0]!==32'd256||accum[95:64]!==32'd508)$fatal(1,"accumulate");
  @(negedge clk);clear=1;@(posedge clk);#1;if(accum!==0)$fatal(1,"clear");
  $display("PASS");$finish;
 end
 initial begin #10000;$fatal(1,"timeout");end
endmodule
