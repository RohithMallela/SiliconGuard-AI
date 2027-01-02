// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module tb;
    reg clk=0, rst=1;
    reg [31:0] instruction, memory_word=32'h80ff7f01;
    wire [31:0] pc_rtl, addr_rtl, data_rtl, pc_gate, addr_gate, data_gate;
    wire [3:0] strobe_rtl, strobe_gate;
    wire read_rtl, trap_rtl, read_gate, trap_gate;
    sg_rv32_ref reference (
        .clk(clk), .rst(rst), .insn_i(instruction), .rdata_i(memory_word),
        .pc_o(pc_rtl), .addr_o(addr_rtl), .wdata_o(data_rtl),
        .wstrb_o(strobe_rtl), .read_o(read_rtl), .trap_o(trap_rtl)
    );
    sg_rv32 routed (
        .clk(clk), .rst(rst), .insn_i(instruction), .rdata_i(memory_word),
        .pc_o(pc_gate), .addr_o(addr_gate), .wdata_o(data_gate),
        .wstrb_o(strobe_gate), .read_o(read_gate), .trap_o(trap_gate)
    );
    always #5 clk=~clk;

    always @* begin
        case (pc_rtl)
             0: instruction=32'h00500093; // x1 = 5
             4: instruction=32'h00000113; // x2 = 0
             8: instruction=32'h00110133; // x2 += x1
            12: instruction=32'hfff08093; // --x1
            16: instruction=32'hfe009ce3; // if x1 != 0 go back to 8
            20: instruction=32'h00202023; // store x2 to 0
            24: instruction=32'h00300183; // load signed byte at 3
            28: instruction=32'h4031d413; // arithmetic shift by 3
            32: instruction=32'h00802223; // store x8 to 4
            36: instruction=32'h0080056f; // jump to 44, link x10 = 40
            44: instruction=32'h00a02423; // store x10 to 8
            48: instruction=32'h00202123; // misaligned store, trap
            default: instruction=32'h00100073;
        endcase
    end

    integer seed, cycle, stores;
    initial begin
        for(seed=0;seed<256;seed=seed+1) begin
            @(negedge clk);
            rst=1;
            memory_word=32'h80ff7f01 ^ (32'h01000000*seed);
            @(posedge clk); #1;
            if ({pc_gate,trap_gate,strobe_gate,read_gate} !== 0) $fatal(1,"gate reset");
            @(negedge clk); rst=0;
            stores=0;
            for(cycle=0;cycle<26;cycle=cycle+1) begin
                #1;
                if ({pc_gate,trap_gate,strobe_gate,read_gate} !==
                    {pc_rtl,trap_rtl,strobe_rtl,read_rtl}) $fatal(1,"control mismatch at pc=%h",pc_rtl);
                if ((read_rtl || (|strobe_rtl)) && addr_gate !== addr_rtl)
                    $fatal(1,"address mismatch at pc=%h",pc_rtl);
                if (|strobe_rtl) begin
                    stores=stores+1;
                    if (data_gate !== data_rtl) $fatal(1,"store mismatch at pc=%h",pc_rtl);
                    case (addr_gate)
                        0: if (data_gate !== 15) $fatal(1,"incorrect loop result");
                        4: if (data_gate !== ($signed({{24{memory_word[31]}},memory_word[31:24]}) >>> 3))
                               $fatal(1,"incorrect sign extension or shift");
                        8: if (data_gate !== 40) $fatal(1,"incorrect link");
                        default: $fatal(1,"unexpected store");
                    endcase
                end
                @(negedge clk);
            end
            if (stores != 3 || trap_gate !== 1 || pc_gate !== 48)
                $fatal(1,"incorrect architectural retirement or trap");
        end
        $display("RV32I routed differential: 6656 checked cycles across 256 workloads");
        $display("PASS");
        $finish;
    end
    initial begin #100000; $fatal(1,"gate simulation timeout"); end
endmodule
