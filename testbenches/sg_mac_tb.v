`timescale 1ns/1ps
module tb;
 reg clk=0,rst=1,clear=0;reg [3:0] enable=0;reg [31:0] a=0,b=0;wire [127:0] accum;
 sg_mac dut(.*);always #5 clk=~clk;
 // Independent signed-integer reference model for all four lanes.
 reg [31:0] expected [0:3];
 integer lane, x, y, k;
 task step_and_check(input reset_i, clear_i, input [3:0] mask,
                     input [31:0] a_i,b_i);
 begin
  @(negedge clk);rst=reset_i;clear=clear_i;enable=mask;a=a_i;b=b_i;
  for(lane=0;lane<4;lane=lane+1)begin
   x=$signed(a_i[lane*8+:8]);y=$signed(b_i[lane*8+:8]);
   if(reset_i||clear_i)expected[lane]=0;
   else if(mask[lane])expected[lane]=expected[lane]+x*y;
  end
  @(posedge clk);#1;
  for(lane=0;lane<4;lane=lane+1)
   if(accum[lane*32+:32]!==expected[lane])
    $fatal(1,"MAC model mismatch lane=%0d mask=%h a=%h b=%h reset=%b clear=%b expected=%h actual=%h",lane,mask,a_i,b_i,reset_i,clear_i,expected[lane],accum[lane*32+:32]);
 end endtask
 initial begin
  @(negedge clk);rst=0;enable=4'b0101;a=32'h027fff80;b=32'h030201ff;
  @(posedge clk);#1;if(accum[31:0]!==32'd128||accum[95:64]!==32'd254||accum[63:32]!==0||accum[127:96]!==0)$fatal(1,"lane math");
  @(posedge clk);#1;if(accum[31:0]!==32'd256||accum[95:64]!==32'd508)$fatal(1,"accumulate");
  @(negedge clk);clear=1;@(posedge clk);#1;if(accum!==0)$fatal(1,"clear");
  // Reset and clear must dominate a fully enabled nonzero product.
  step_and_check(1,0,4'hf,32'h80808080,32'h7f7f7f7f);
  step_and_check(0,0,4'hf,32'h807fff01,32'h807f01ff);
  step_and_check(0,0,4'h0,32'hffffffff,32'hffffffff);
  step_and_check(0,1,4'hf,32'h80808080,32'h80808080);
  // 256 reproducible vectors, all 16 masks, distinct lane operands.
  for(k=0;k<256;k=k+1)
   step_and_check((k==91),(k==173),k[3:0],
     32'h807f01ff ^ (32'h0103070b*k),
     32'hff01807f ^ (32'h0d050311*k));
  step_and_check(1,1,4'hf,32'h7f7f7f7f,32'h80808080);
  // 2^17 * (-128 * -128) reaches 0x80000000. Keep going through wrap.
  for(k=0;k<262145;k=k+1)
   step_and_check(0,0,4'hf,32'h80808080,32'h80808080);
  if(accum!=={4{32'h00004000}})$fatal(1,"modular wrap");
  $display("MAC reference-model regression: 261 checked cycles, directed checks and 262145 wrap cycles");
  $display("PASS");$finish;
 end
 initial begin #3000000;$fatal(1,"timeout");end
endmodule
