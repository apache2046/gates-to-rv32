// 会给自己测试的 alu4。平时它就是一个 alu4；start 来一个脉冲，它自己出题、自己收答案，
// 走完 COUNT 组之后 done 变 1，pass 说明签名对不对。外面的测试机只要看这两根线
module alu4_bist #(
    parameter int          COUNT  = 1000,
    parameter logic [15:0] GOLDEN = 16'h0000       // 标准签名：拿好的电路跑一次得到的
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        start,
    output logic        done,
    output logic        pass,
    output logic [15:0] signature,
    input  logic [3:0]  a,
    input  logic [3:0]  b,
    input  logic [2:0]  op,
    output logic [3:0]  y,
    output logic        cout,
    output logic        zero
);
    localparam int CW = $clog2(COUNT + 1);

    logic          run;                            // 正在自测
    logic [CW-1:0] left;                           // 还剩几组
    logic [10:0]   cut_in;
    /* verilator lint_off UNUSEDSIGNAL */
    logic [15:0]   question;                       // 16 位的 LFSR 只用其中 11 位：位数多一些，组合才不会很快重复
    /* verilator lint_on UNUSEDSIGNAL */

    always_ff @(posedge clk) begin
        if (rst) begin
            run  <= 1'b0;
            done <= 1'b0;
            left <= '0;
        end else if (start) begin
            run  <= 1'b1;
            done <= 1'b0;
            left <= CW'(COUNT);
        end else if (run) begin
            left <= left - 1'b1;
            if (left == CW'(1)) begin
                run  <= 1'b0;
                done <= 1'b1;
            end
        end
    end

    lfsr u_ask (.clk (clk), .rst (rst || start), .en (run), .q (question));

    // 自测的时候，输入改由 LFSR 给。这一排选择器就是自测试在正常路径上留下的代价
    assign cut_in = run ? question[10:0] : {op, b, a};
    alu4 u_cut (.a (cut_in[3:0]), .b (cut_in[7:4]), .op (cut_in[10:8]),
                .y (y), .cout (cout), .zero (zero));

    misr u_answer (.clk (clk), .rst (rst || start), .en (run),
                   .d ({10'b0, zero, cout, y}), .q (signature));

    assign pass = done && (signature == GOLDEN);
endmodule
