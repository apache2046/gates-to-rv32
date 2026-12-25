// 同一块 1024 × 32 的存储器，读口都写成异步的（assign），只是旁边的触发器放在不同的地方。
// 块 RAM 只会同步读：综合器要找一排触发器并进去，凑成“同步读”。找得到，两块 DP16KD；找不到，用小 RAM 拼，上千个查找表。
module ff_after (                                   // 读出来马上寄存：处理器的“取指 → 译码”寄存器就是这样
    input  logic        clk,
    input  logic        we,
    input  logic [9:0]  waddr,
    input  logic [9:0]  raddr,
    input  logic [31:0] wdata,
    output logic [31:0] q
);
    (* no_rw_check *) logic [31:0] mem [1024];
    logic [31:0] rdata;
    always_ff @(posedge clk) if (we) mem[waddr] <= wdata;
    assign rdata = mem[raddr];
    always_ff @(posedge clk) q <= rdata;
endmodule

module ff_before (                                  // 地址先寄存一拍
    input  logic        clk,
    input  logic        we,
    input  logic [9:0]  waddr,
    input  logic [9:0]  raddr,
    input  logic [31:0] wdata,
    output logic [31:0] q
);
    (* no_rw_check *) logic [31:0] mem [1024];
    logic [9:0] raddr_q;
    always_ff @(posedge clk) begin
        if (we) mem[waddr] <= wdata;
        raddr_q <= raddr;
    end
    assign q = mem[raddr_q];
endmodule

module ff_later (                                   // 触发器还在，但是和存储器之间隔着一个加法器
    input  logic        clk,
    input  logic        we,
    input  logic [9:0]  waddr,
    input  logic [9:0]  raddr,
    input  logic [31:0] wdata,
    output logic [31:0] q
);
    (* no_rw_check *) logic [31:0] mem [1024];
    logic [31:0] rdata;
    always_ff @(posedge clk) if (we) mem[waddr] <= wdata;
    assign rdata = mem[raddr];
    always_ff @(posedge clk) q <= rdata + 32'd1;
endmodule
