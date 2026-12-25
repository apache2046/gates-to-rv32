// 同步 RAM：一个写口、一个读口。core_sys 里成块的存储（cache 的数据和 tag、预测器的表）都用它，
// 所以换成 FPGA 的 block RAM 或 ASIC 的 SRAM 宏时，只动这一个文件。
//
// 用它的人要守三条约定，都是真实 SRAM 的脾气：
//   · 地址在时钟沿送进去，数据下一个周期才出来；每个周期都在读，不会替你保持上一次的数据。
//   · 没有复位：上电后的内容不确定，谁用谁负责清。
//   · 同一个周期又读又写同一个地址，读出来的东西作废：可能是旧的、新的，也可能什么都不是。
//     仿真里每次随机挑一种，免得有人不小心依赖它；上层看到这种情形就再读一次。
module ram #(
    parameter int DEPTH = 512,                  // 2 的幂
    parameter int WIDTH = 32,
    parameter int LANE  = WIDTH                 // 一个写使能管几位；按字节写就是 8
) (
    input  logic                     clk,
    input  logic [$clog2(DEPTH)-1:0] raddr,
    output logic [WIDTH-1:0]         rdata,
    input  logic [WIDTH/LANE-1:0]    we,
    input  logic [$clog2(DEPTH)-1:0] waddr,
    input  logic [WIDTH-1:0]         wdata
);
    // no_rw_check：告诉 Yosys 不必为“同时读写同一个地址”补电路，理由就是上面第三条
    (* no_rw_check *) logic [WIDTH-1:0] mem [DEPTH];

    always_ff @(posedge clk)
        for (int i = 0; i < WIDTH / LANE; i++)
            if (we[i]) mem[waddr][LANE*i +: LANE] <= wdata[LANE*i +: LANE];

`ifdef SYNTHESIS
    always_ff @(posedge clk) rdata <= mem[raddr];
`elsif FORMAL
    (* anyseq *) logic [WIDTH-1:0] junk;        // 形式验证：是什么都有可能，由求解器任意取
    always_ff @(posedge clk) rdata <= (we != '0 && waddr == raddr) ? junk : mem[raddr];
`else
    // 只给取反的数据还不够刁钻：它一看就是错的。“tag 已经是新的，数据还是旧的”才真正骗得过人
    function automatic logic [WIDTH-1:0] junk(input logic [WIDTH-1:0] old, input logic [31:0] r);
        logic [WIDTH-1:0] fresh, mix;
        fresh = old;
        for (int i = 0; i < WIDTH / LANE; i++)
            if (we[i]) fresh[LANE*i +: LANE] = wdata[LANE*i +: LANE];
        mix = WIDTH'({(WIDTH / 32 + 1){r}});
        case (r[31:30])
            2'd0:    junk = ~old;
            2'd1:    junk = old;
            2'd2:    junk = fresh;
            default: junk = (old & mix) | (fresh & ~mix);
        endcase
    endfunction
    always_ff @(posedge clk)
        rdata <= (we != '0 && waddr == raddr) ? junk(mem[raddr], $urandom) : mem[raddr];
`endif
endmodule
