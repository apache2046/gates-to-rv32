// FIFO 的检查器：只看端口，不看内部。和 labs/sva 里的是同一份，仿真和形式验证都用它。
module fifo_chk #(
    parameter int  WIDTH = 8,
    parameter int  DEPTH = 4,
    localparam int CW    = $clog2(DEPTH + 1)
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             in_valid,
    input  logic             in_ready,
    input  logic             out_valid,
    input  logic             out_ready,
    input  logic [WIDTH-1:0] out_data,
    output logic [CW-1:0]    count              // 按握手记录推算，队列里现在应当有几个数据
);
    logic             push, pop;
    logic             held;                     // 上一个周期 out_valid 为 1，但没被取走
    logic [WIDTH-1:0] held_data;

    assign push = in_valid  && in_ready;
    assign pop  = out_valid && out_ready;

    always_ff @(posedge clk) begin
        if (rst) begin
            count <= '0;
            held  <= 1'b0;
        end else begin
            count     <= count + CW'(push) - CW'(pop);
            held      <= out_valid && !out_ready;
            held_data <= out_data;
        end
    end

    always @(posedge clk) begin
        if (!rst) begin
            // 没满就得肯收，满了就不许收
            a_ready:  assert (in_ready  == (count != CW'(DEPTH)));
            // 非空就得给数据，空了就不许给
            a_valid:  assert (out_valid == (count != '0));
            // 没被取走的数据不许变
            a_stable: assert (!held || (out_valid && out_data == held_data));
        end
    end
endmodule
