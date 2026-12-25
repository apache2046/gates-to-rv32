// 测试台用的 APB 外设：64 个可读写的字，每次传输随机等 0 – 3 个周期；超出 64 个字的地址回答 pslverr
`timescale 1ns/1ps
module apb_mem #(
    parameter int SEED = 5
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        psel,
    input  logic        penable,
    input  logic        pwrite,
    input  logic [31:0] paddr,
    input  logic [31:0] pwdata,
    input  logic [3:0]  pstrb,
    output logic [31:0] prdata,
    output logic        pready,
    output logic        pslverr
);
    logic [31:0] mem [0:63];
    int          seed = SEED;
    logic [1:0]  need = 2'd0, waited = 2'd0;
    logic [5:0]  at;

    assign at      = paddr[7:2];
    assign pready  = (waited == need);
    assign pslverr = psel && penable && pready && (paddr[11:8] != 4'd0);
    assign prdata  = pready ? mem[at] : 32'hxxxx_xxxx;            // 没准备好的时候，数据线上什么都不保证

    always @(posedge clk) begin
        if (rst || !(psel && penable) || pready) begin
            waited <= 2'd0;
            need   <= 2'($random(seed));
        end else begin
            waited <= waited + 2'd1;
        end
        if (psel && penable && pready && pwrite && paddr[11:8] == 4'd0)
            for (int i = 0; i < 4; i++)
                if (pstrb[i]) mem[at][8*i +: 8] <= pwdata[8*i +: 8];
    end
endmodule
