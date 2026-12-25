// 四格的队列，每个周期最多进一个，出 0 – 2 个。出队的时候，后面的往前搬：晚到的 pop 要管住每一只触发器。改成内容不动、只动指针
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
    logic [3:0][W-1:0] q, q_next;               // q[0] 永远是队头
    logic [2:0]        kept;
    assign head   = q[0];
    assign second = q[1];
    assign kept   = count - {1'b0, pop};
    always_comb begin
        case (pop)
            2'd0:    q_next = q;
            2'd1:    q_next = {q[3], q[3], q[2], q[1]};
            default: q_next = {q[3], q[3], q[3], q[2]};
        endcase
        if (push) q_next[kept[1:0]] = din;
    end
    always_ff @(posedge clk) begin
        q     <= q_next;
        count <= rst ? 3'd0 : kept + {2'b0, push};
    end
endmodule
