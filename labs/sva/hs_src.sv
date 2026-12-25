// 形式验证用的一对收发双方。BAD = 0 时守规矩，1 – 4 各破一条，用来检验 hs_checker 抓不抓得住。
// go、d、lazy 都是求解器随便给的：什么时候想发、发什么、接收方想不想偷懒。
module hs_src #(
    parameter int BAD = 0          // 1 中途放下 valid   2 中途换数据   3 复位期间举着 valid   4 接收方一直不收
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       go,
    input  logic [7:0] d,
    input  logic       lazy
);
    logic       valid, ready;
    logic [7:0] data;
    logic [1:0] lazed;             // 接收方已经连着偷懒了几个周期

    always @(posedge clk) begin
        if (rst) begin
            valid <= (BAD == 3);
        end else if (!valid || ready) begin
            valid <= go;
            data  <= d;
        end else begin
            if (BAD == 1 && !go) valid <= 1'b0;
            if (BAD == 2)        data  <= d;
        end
    end

    // 守规矩的接收方最多连着偷懒 3 个周期
    assign ready = !lazy || (BAD != 4 && lazed == 2'd3);
    always @(posedge clk)
        if (rst || !valid || ready) lazed <= 2'd0;
        else if (lazed != 2'd3)     lazed <= lazed + 2'd1;

    hs_checker #(.WIDTH(8), .MAX_WAIT(3)) chk (.clk(clk), .rst(rst), .valid(valid), .ready(ready), .data(data));

`ifdef FORMAL
    // 从复位开始：第一个周期 rst 为 1，之后随求解器的便
    logic first;
    initial first = 1'b1;
    always @(posedge clk) begin
        first <= 1'b0;
        if (first) assume (rst);
    end
`endif
endmodule
