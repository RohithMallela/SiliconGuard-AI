// SPDX-License-Identifier: MIT
module sg_mac(input wire clk,rst,clear, input wire [3:0] enable,
 input wire [31:0] a,b, output wire [127:0] accum);
 genvar i;
 generate for(i=0;i<4;i=i+1) begin: lane
  wire signed [7:0] x=$signed(a[i*8+:8]);
  wire signed [7:0] y=$signed(b[i*8+:8]);
  wire signed [15:0] product=x*y;
  reg signed [31:0] q;
  always @(posedge clk) begin
   if(rst||clear)q<=0;
   else if(enable[i])q<=q+{{16{product[15]}},product};
  end
  assign accum[i*32+:32]=q;
 end endgenerate
endmodule
