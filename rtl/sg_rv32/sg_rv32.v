// SPDX-License-Identifier: MIT
// Single-cycle RV32I research benchmark. Harvard ports have zero wait states.
// External memory supplies the aligned word containing addr_o (little endian).
// Misaligned accesses, illegal instructions, ECALL and EBREAK halt until reset.
module sg_rv32(
    input wire clk, rst,
    input wire [31:0] insn_i, rdata_i,
    output reg [31:0] pc_o,
    output wire [31:0] addr_o, wdata_o,
    output wire [3:0] wstrb_o,
    output wire read_o,
    output reg trap_o
);
    reg [31:0] regs [1:31];
    wire [4:0] rd = insn_i[11:7];
    wire [4:0] rs1 = insn_i[19:15];
    wire [4:0] rs2 = insn_i[24:20];
    wire [2:0] funct3 = insn_i[14:12];
    wire [6:0] funct7 = insn_i[31:25];
    wire [6:0] op = insn_i[6:0];
    wire [31:0] a = rs1 == 0 ? 0 : regs[rs1];
    wire [31:0] b = rs2 == 0 ? 0 : regs[rs2];
    wire [31:0] imm_i = {{20{insn_i[31]}},insn_i[31:20]};
    wire [31:0] imm_s = {{20{insn_i[31]}},insn_i[31:25],insn_i[11:7]};
    wire [31:0] imm_b = {{19{insn_i[31]}},insn_i[31],insn_i[7],
                         insn_i[30:25],insn_i[11:8],1'b0};
    wire [31:0] imm_u = {insn_i[31:12],12'b0};
    wire [31:0] imm_j = {{11{insn_i[31]}},insn_i[31],insn_i[19:12],
                         insn_i[20],insn_i[30:21],1'b0};
    wire reg_op = op == 7'h33;
    wire [31:0] rhs = reg_op ? b : imm_i;
    wire [31:0] pc4 = pc_o + 32'd4;
    assign addr_o = a + ((op == 7'h23) ? imm_s : imm_i);
    wire [4:0] shift = {addr_o[1:0],3'b0};
    wire [31:0] data = rdata_i >> shift;
    assign wdata_o = b << shift;

    reg [31:0] next_pc, result;
    reg [3:0] mask;
    reg write_rd, load, illegal, taken;
    wire fault = illegal || (next_pc[1:0] != 0);
    wire retire = !rst && !trap_o && !fault;
    assign wstrb_o = retire ? mask : 4'b0;
    assign read_o = retire && load;

    always @* begin
        next_pc = pc4;
        result = 0;
        write_rd = 0;
        load = 0;
        mask = 0;
        taken = 0;
        illegal = 0;
        case (op)
            7'h37: begin write_rd = 1; result = imm_u; end
            7'h17: begin write_rd = 1; result = pc_o + imm_u; end
            7'h6f: begin write_rd = 1; result = pc4; next_pc = pc_o + imm_j; end
            7'h67: begin
                illegal = funct3 != 0;
                write_rd = 1;
                result = pc4;
                next_pc = (a + imm_i) & 32'hfffffffe;
            end
            7'h63: begin
                case (funct3)
                    0: taken = a == b;
                    1: taken = a != b;
                    4: taken = $signed(a) < $signed(b);
                    5: taken = $signed(a) >= $signed(b);
                    6: taken = a < b;
                    7: taken = a >= b;
                    default: illegal = 1;
                endcase
                if (taken) next_pc = pc_o + imm_b;
            end
            7'h13, 7'h33: begin
                write_rd = 1;
                if (reg_op && funct7 != 0 &&
                    !(funct7 == 7'h20 && (funct3 == 0 || funct3 == 5))) illegal = 1;
                case (funct3)
                    0: result = (reg_op && insn_i[30]) ? a-rhs : a+rhs;
                    1: begin
                        if (funct7 != 0) illegal = 1;
                        result = a << rhs[4:0];
                    end
                    2: result = {31'b0, $signed(a) < $signed(rhs)};
                    3: result = {31'b0, a < rhs};
                    4: result = a ^ rhs;
                    5: begin
                        if (funct7 != 0 && funct7 != 7'h20) illegal = 1;
                        if (insn_i[30]) result = $signed(a) >>> rhs[4:0];
                        else result = a >> rhs[4:0];
                    end
                    6: result = a | rhs;
                    7: result = a & rhs;
                endcase
            end
            7'h03: begin
                write_rd = 1;
                load = 1;
                case (funct3)
                    0: result = {{24{data[7]}},data[7:0]};
                    1: begin result = {{16{data[15]}},data[15:0]}; illegal = addr_o[0]; end
                    2: begin result = data; illegal = addr_o[1:0] != 0; end
                    4: result = {24'b0,data[7:0]};
                    5: begin result = {16'b0,data[15:0]}; illegal = addr_o[0]; end
                    default: illegal = 1;
                endcase
            end
            7'h23: begin
                case (funct3)
                    0: mask = 4'b0001 << addr_o[1:0];
                    1: begin mask = 4'b0011 << addr_o[1:0]; illegal = addr_o[0]; end
                    2: begin mask = 4'b1111; illegal = addr_o[1:0] != 0; end
                    default: illegal = 1;
                endcase
            end
            7'h0f: illegal = funct3 != 0; // FENCE, no outstanding memory requests
            default: illegal = 1;
        endcase
    end

    // As on real cores, only x0 is guaranteed before a program initializes registers.
    always @(posedge clk) begin
        if (rst) begin
            pc_o <= 0;
            trap_o <= 0;
        end else if (!trap_o) begin
            if (fault) trap_o <= 1;
            else begin
                pc_o <= next_pc;
                if (write_rd && rd != 0) regs[rd] <= result;
            end
        end
    end
endmodule
