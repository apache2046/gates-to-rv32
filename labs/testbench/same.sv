// 两份 FIFO 接同样的输入，交给求解器去找：有没有哪一串输入，能让它们的表现出现“要紧的不同”？
// 找得到：这处改动真的改坏了电路，测试台没有抓住，是测试台的漏洞。
// 证明了找不到：改了也看不出来，这种变异体叫等价变异体，不该算在测试台头上。
// out_valid 为 0 时 out_data 是多少都行，所以只在 out_valid 为 1 时比数据。
module same (
    input logic       clk,
    input logic       rst,
    input logic       in_valid,
    input logic [1:0] in_data,
    input logic       out_ready
);
    logic       a_ready, b_ready, a_valid, b_valid;
    logic [1:0] a_data, b_data;

    good #(.WIDTH(2), .DEPTH(4)) a (
        .clk(clk), .rst(rst),
        .in_valid(in_valid), .in_ready(a_ready),   .in_data(in_data),
        .out_valid(a_valid), .out_ready(out_ready), .out_data(a_data));
    bad  #(.WIDTH(2), .DEPTH(4)) b (
        .clk(clk), .rst(rst),
        .in_valid(in_valid), .in_ready(b_ready),   .in_data(in_data),
        .out_valid(b_valid), .out_ready(out_ready), .out_data(b_data));

    logic started = 1'b0;                       // 第一个周期必须复位，之后随便什么时候再复位
    always_ff @(posedge clk) started <= 1'b1;
    always_comb if (!started) assume (rst);

    always_comb if (started && !rst) begin
        a_same_ready: assert (a_ready == b_ready);
        a_same_valid: assert (a_valid == b_valid);
        a_same_data:  assert (!a_valid || a_data == b_data);
    end
endmodule
