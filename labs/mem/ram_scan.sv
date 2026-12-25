// 把一块同步读的 RAM 从头到尾读一遍，求全部单元的和。
// start 给一个周期的脉冲就开始；算完之后 done 给一个周期的脉冲，这时 sum 是最终结果。
module ram_scan #(
    parameter  int DEPTH = 8,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic          clk,
    input  logic          rst,
    input  logic          start,
    output logic [AW-1:0] raddr,         // 接到 RAM 的读地址
    input  logic [7:0]    rdata,         // RAM 的读出数据，比地址晚一个周期
    output logic          done,
    output logic [15:0]   sum
);
    logic busy;                          // 这个周期给出的地址算数
    logic vld;                           // 这个周期拿到的数据算数

    always_ff @(posedge clk) begin
        if (rst) begin
            busy <= 1'b0;
            vld  <= 1'b0;
            done <= 1'b0;
        end else begin
            if (start) begin
                busy  <= 1'b1;
                raddr <= '0;
                sum   <= '0;
            end else if (busy) begin
                raddr <= raddr + 1'b1;
                if (raddr == AW'(DEPTH - 1)) busy <= 1'b0;
            end
            vld  <= busy;                          // 数据晚一个周期，“算数”的标记也晚一个周期
            if (vld) sum <= sum + 16'(rdata);
            done <= vld && !busy;                  // 最后一个数正在加进去
        end
    end
endmodule
