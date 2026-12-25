// 参考答案：只写几个字节 = 先读出来改正，下一个周期换掉那几个字节，重新编码写回去
module ram_ecc (
    input  logic        clk,
    input  logic        rst,
    input  logic        req,
    output logic        ready,
    input  logic [3:0]  wstrb,
    input  logic [7:0]  addr,
    input  logic [31:0] wdata,
    output logic [31:0] rdata,
    output logic        bad
);
    logic [38:0] mem [256];
    logic [38:0] code_in, code_out;             // 要写进 RAM 的 39 位；从 RAM 读出来的 39 位
    logic [31:0] word;                          // 要编码的 32 位
    logic [7:0]  a;
    logic        we, re, fixed;

    secded_enc enc (.d(word), .c(code_in));
    secded_dec dec (.c(code_out), .d(rdata), .fixed(fixed), .bad(bad));

    always_ff @(posedge clk) begin              // 一个周期只动一次 RAM：要么写，要么读
        if (we)      mem[a]   <= code_in;
        else if (re) code_out <= mem[a];
    end

    logic        merge;                         // 这个周期把合好的字写回去
    logic [7:0]  addr_q;
    logic [31:0] wdata_q;
    logic [3:0]  wstrb_q;

    assign ready = !merge;
    assign a     = merge ? addr_q : addr;
    assign we    = merge || (req && wstrb == 4'b1111);
    assign re    = !merge && req && (wstrb != 4'b1111);     // 只写几个字节，也从读开始

    always_ff @(posedge clk) begin
        if (rst) merge <= 1'b0;
        else     merge <= ready && req && (wstrb != 4'b0000) && (wstrb != 4'b1111);
        if (ready) begin
            addr_q  <= addr;
            wdata_q <= wdata;
            wstrb_q <= wstrb;
        end
    end

    always_comb begin
        word = merge ? wdata_q : wdata;
        for (int i = 0; i < 4; i++)         // 没有写的字节从旧字里来：用改正过的 rdata
            if (merge && !wstrb_q[i]) word[8*i +: 8] = rdata[8*i +: 8];
    end
endmodule
