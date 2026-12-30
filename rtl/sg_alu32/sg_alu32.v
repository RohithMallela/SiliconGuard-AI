// SPDX-License-Identifier: MIT
// Registered input/output; synchronous active-high reset. No backpressure.
module sg_alu32(input wire clk, rst, in_valid,
 input wire [31:0] a,b,input wire [3:0] op,
 output reg out_valid,output reg [31:0] result,output reg carry,overflow,zero);
 reg valid_q;reg [31:0] a_q,b_q;reg [3:0] op_q;
 reg [32:0] wide;reg [31:0] r;reg c,v;
 always @* begin
  wide=33'b0;r=32'b0;c=1'b0;v=1'b0;
  case(op_q)
   4'd0:begin wide={1'b0,a_q}+{1'b0,b_q};r=wide[31:0];c=wide[32];v=(a_q[31]==b_q[31])&&(r[31]!=a_q[31]);end
   4'd1:begin wide={1'b0,a_q}+{1'b0,~b_q}+33'd1;r=wide[31:0];c=wide[32];v=(a_q[31]!=b_q[31])&&(r[31]!=a_q[31]);end
   4'd2:r=a_q&b_q;4'd3:r=a_q|b_q;4'd4:r=a_q^b_q;
   4'd5:r=a_q<<b_q[4:0];4'd6:r=a_q>>b_q[4:0];4'd7:r=$signed(a_q)>>>b_q[4:0];
   4'd8:r={31'b0,($signed(a_q)<$signed(b_q))};4'd9:r={31'b0,(a_q<b_q)};
   default:r=0;
  endcase
 end
 always @(posedge clk) begin
  if(rst)begin valid_q<=0;out_valid<=0;a_q<=0;b_q<=0;op_q<=0;result<=0;carry<=0;overflow<=0;zero<=1;end
  else begin valid_q<=in_valid; a_q<=a;b_q<=b;op_q<=op;out_valid<=valid_q;
   if(valid_q)begin result<=r;carry<=c;overflow<=v;zero<=(r==0);end
  end
 end
endmodule
