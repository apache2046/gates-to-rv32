// 一个 start / done 接口的平方器，每次要算 8 个周期（练习 wrap 用，不要改它）
//   start   空闲的时候给一个周期的 1，同时给出 x
//   busy    正在算；这时候给 start 没有用
//   done    算完了，只有一个周期是 1；y 也只在这个周期里有效
module slowsq (
    input  logic        clk,
    input  logic        rst,
    input  logic        start,
    input  logic [7:0]  x,
    output logic        busy,
    output logic        done,
    output logic [15:0] y
);
    logic [15:0] acc, a;
    logic [7:0]  b;
    logic [2:0]  k;

    always_ff @(posedge clk) begin
        if (rst) begin
            busy <= 1'b0;
            done <= 1'b0;
        end else begin
            done <= busy && (k == 3'd7);
            if (start && !busy)            busy <= 1'b1;
            else if (busy && k == 3'd7)    busy <= 1'b0;
        end
    end

    always_ff @(posedge clk) begin
        if (start && !busy) begin
            acc <= '0;
            a   <= {8'd0, x};
            b   <= x;
            k   <= 3'd0;
        end else if (busy) begin
            if (b[0]) acc <= acc + a;
            a <= a << 1;
            b <= b >> 1;
            k <= k + 1'b1;
        end
    end

    assign y = done ? acc : 'x;                  // 别的时候是什么都不保证
endmodule
