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
 // A transaction accepted at edge N must retire at edge N+1 unless reset.
 reg pending;
 reg [31:0] next_r, expected_r;
 reg next_c, next_v, expected_c, expected_v;
 reg [31:0] seed_a, seed_b;
 integer k;
 task cycle(input reset_i, valid_i, input [31:0] x,y, input [3:0] f);
 reg [32:0] unsigned_sum;
 reg signed [32:0] sx, sy, signed_result;
 begin
  @(negedge clk);
  rst=reset_i; in_valid=valid_i; a=x; b=y; op=f;
  @(posedge clk); #1;
  if(reset_i) begin
   pending=0; expected_r=0; expected_c=0; expected_v=0;
  end else if(pending) begin
   expected_r=next_r; expected_c=next_c; expected_v=next_v;
  end
  if({out_valid,result,carry,overflow,zero} !==
     {pending,expected_r,expected_c,expected_v,(expected_r==0)})
    $fatal(1,"retirement mismatch cycle=%0d valid=%b data=%h expected=%h",k,out_valid,result,expected_r);
  pending=valid_i && !reset_i;
  sx={x[31],x}; sy={y[31],y};
  next_c=0; next_v=0;
  case(f)
   0,1: begin
    unsigned_sum={1'b0,x}+{1'b0,y};
    signed_result=(f==0) ? sx+sy : sx-sy;
    next_r=signed_result[31:0];
    next_v=(signed_result[32]!=signed_result[31]);
    next_c=(f==0) ? unsigned_sum[32] : (x>=y);
   end
   2: next_r=x&y;
   3: next_r=x|y;
   4: next_r=x^y;
   5: next_r=x<<(y%32);
   6: next_r=x>>(y%32);
   7: next_r=sx>>>(y%32);
   8: next_r=(sx<sy);
   9: next_r=(x<y);
   default: next_r=0;
  endcase
 end endtask
 initial begin
  @(negedge clk);rst=0;
  check(32'hffffffff,1,0,0,1,0);check(32'h7fffffff,1,0,32'h80000000,0,1);
  check(0,1,1,32'hffffffff,0,0);check(32'h80000000,1,1,32'h7fffffff,1,1);
  check(10,12,2,8,0,0);check(10,12,3,14,0,0);check(10,12,4,6,0,0);
  check(1,31,5,32'h80000000,0,0);check(32'h80000000,31,6,1,0,0);check(32'h80000000,31,7,32'hffffffff,0,0);
  check(32'hffffffff,1,8,1,0,0);check(32'hffffffff,1,9,0,0,0);check(1,2,15,0,0,0);
  k=-1;
  cycle(1,1,0,0,0);
  seed_a=32'h1234abcd; seed_b=32'h87654321;
  for(k=0;k<4096;k=k+1) begin
   seed_a=seed_a*32'd1664525+32'd1013904223;
   seed_b={seed_b[30:0],seed_b[31]^seed_b[21]^seed_b[1]^seed_b[0]};
   cycle(k%257==256,k%11!=0,seed_a,seed_b,k[3:0]);
  end
  cycle(0,0,0,0,0);
  cycle(0,0,0,0,0);
  $display("ALU retirement scoreboard: 4096 generated cycles plus reset and drain");
  $display("PASS");$finish;
 end
 initial begin #60000;$fatal(1,"timeout");end
endmodule
