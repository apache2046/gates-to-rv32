// iqueue.sv 的一份拷贝，改坏了一处。先让测试去找，再来和原文件比较
// 取指队列：一个周期最多进两条、出两条。最老的两条永远在 out0、out1，出去几条，后面的就往前挪几格。
// 它把“取到几条”和“送走几条”隔开：这一对只走了一条，剩下的那条留在队头，下个周期和后面的重新配对
module iqueue #(
    parameter int W     = 97,                 // 每格多少位
    parameter int DEPTH = 4                   // 几格，至少 2
) (
    input  logic                       clk,
    input  logic                       rst,       // 复位，也用来把整个队列作废
    input  logic [1:0]                 push,      // 这个周期放进来几条（0、1、2），in0 是老的那条
    input  logic [W-1:0]               in0,
    input  logic [W-1:0]               in1,
    input  logic [1:0]                 pop,       // 这个周期取走几条
    output logic [$clog2(DEPTH+1)-1:0] count,     // 现在有几条
    output logic [W-1:0]               out0,
    output logic [W-1:0]               out1,
    output logic                       room       // 取走 pop 条之后，还放得下两条
);
    localparam int CW = $clog2(DEPTH + 1);

    logic [DEPTH-1:0][W-1:0] slot;
    logic [CW-1:0]           left;                // 取走之后还剩几条

    assign left = count - CW'(pop);
    assign room = (int'(left) + 1 <= DEPTH);
    assign out0 = slot[0];
    assign out1 = slot[1];

    always_ff @(posedge clk) begin
        if (rst) count <= '0;
        else     count <= left + CW'(push);
    end

    // 第 i 格的下一个值：前面走了 pop 条，所以原来第 i + pop 格的挪过来；没有那么多就接新来的
    always_ff @(posedge clk) begin
        for (int i = 0; i < DEPTH; i++) begin
            if (i < int'(left)) slot[i] <= slot[i + int'(pop)];
            else                slot[i] <= (i == int'(left)) ? in0 : in1;
        end
    end
endmodule
