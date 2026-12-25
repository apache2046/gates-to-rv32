// 存储器自测试：照着 march_table 里的一张表，走完整块存储器，读出来不对就报 fail
module march #(
    parameter int AW = 3                            // 地址的位数：2^AW 个格子
) (
    input  logic          clk,
    input  logic          rst,
    input  logic          start,
    input  logic [1:0]    algo,                     // 用哪一张表
    output logic          done,
    output logic          fail,                     // 有一次读出来不对就变 1，一直保持
    // 接存储器：给地址的下一个周期才读到数据
    output logic          we,
    output logic          re,
    output logic [AW-1:0] addr,
    output logic          wdata,
    input  logic          rdata
);
    logic [2:0]    line;                            // 走到表的第几行
    logic          last, down, two;
    logic [1:0]    op0, op1, op;
    logic          run, second;                     // second：正在做第二个操作
    logic [AW-1:0] count;                           // 这一行走了几个格子
    logic          end_addr, end_line, value;

    march_table u_table (.algo (algo), .line (line), .el ({last, down, two, op0, op1}));

    assign op       = second ? op1 : op0;
    assign value    = op[0] ^ (algo == 2'd1 && addr[0]);       // 1 号表是棋盘格：奇数格的值取反
    assign end_addr = second || !two;
    assign end_line = end_addr && (&count);
    assign addr     = down ? ~count : count;                   // 从大到小：把计数取反就行
    assign we       = run && op[1];
    assign re       = run && !op[1];
    assign wdata    = value;

    // 先做完一个格子上的操作，再换格子，再换行
    always_ff @(posedge clk) begin
        if (rst || start) begin
            run    <= start && !rst;
            second <= 1'b0;
            count  <= '0;
            line   <= '0;
        end else if (run) begin
            second <= !end_addr;
            if (end_addr) count <= count + 1'b1;
            if (end_line) line  <= line + 1'b1;
            if (end_line && last) run <= 1'b0;
        end
    end

    // 数据晚一个周期才到，所以“应当是几”也要跟着晚一个周期
    logic expect_valid, expect_data;

    always_ff @(posedge clk) begin
        if (rst || start) begin
            expect_valid <= 1'b0;
            expect_data  <= 1'b0;
            fail         <= 1'b0;
            done         <= 1'b0;
        end else begin
            expect_valid <= re;
            expect_data  <= value;
            if (expect_valid && rdata != expect_data) fail <= 1'b1;
            if (!run && !expect_valid) done <= 1'b1;
        end
    end
endmodule
