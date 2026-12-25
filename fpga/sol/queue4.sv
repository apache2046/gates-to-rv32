// 四格的队列，每个周期最多进一个，出 0 – 2 个。内容放进去就不动，出队只改指针。
module queue4 #(
    parameter int W = 72
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         push,                  // 队列不满才会给 1
    input  logic [W-1:0] din,
    input  logic [1:0]   pop,                   // 这个周期用掉几个。这个信号来得很晚
    output logic [W-1:0] head,                  // 队头
    output logic [W-1:0] second,                // 队头后面那一个
    output logic [2:0]   count                  // 里面有几个
);
    logic [W-1:0] q [4];                        // 异步读，正好是查找表改成的小 RAM
    logic [1:0]   wptr, rptr;
    assign head   = q[rptr];
    assign second = q[rptr + 2'd1];
    always_ff @(posedge clk) begin
        if (push) q[wptr] <= din;
        if (rst) begin
            wptr  <= 2'd0;
            rptr  <= 2'd0;
            count <= 3'd0;
        end else begin
            wptr  <= wptr + {1'b0, push};
            rptr  <= rptr + pop;
            count <= count - {1'b0, pop} + {2'b0, push};
        end
    end
endmodule
