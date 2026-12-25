// 存储器自测试：照着 march_table 里的一张表，走完整块存储器，读出来不对就报 fail
module march #(
    parameter int AW = 3
) (
    input  logic          clk,
    input  logic          rst,
    input  logic          start,
    input  logic [1:0]    algo,
    output logic          done,
    output logic          fail,
    output logic          we,
    output logic          re,
    output logic [AW-1:0] addr,
    output logic          wdata,
    input  logic          rdata
);
    logic [2:0]    line;
    logic          last, down, two;
    logic [1:0]    op0, op1, op;
    logic          run, second;
    logic [AW-1:0] count;
    logic          end_addr, end_line, value;

    march_table u_table (.algo (algo), .line (line), .el ({last, down, two, op0, op1}));

    assign op       = second ? op1 : op0;
    assign value    = op[0] ^ (algo == 2'd1 && addr[0]);
    assign end_addr = second || !two;
    assign end_line = end_addr && (&count);
    assign addr     = count;
    assign we       = run && op[1];
    assign re       = run && !op[1];
    assign wdata    = value;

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
