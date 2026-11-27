// FIFO 的检查器：只看端口，不看内部。里面是几条“任何时候都必须成立”的断言。
// 仿真时把它例化在测试台里；形式验证时原样再用一次。
module fifo_chk #(
    parameter int  WIDTH = 8,
    parameter int  DEPTH = 4,
    localparam int CW    = $clog2(DEPTH + 1)
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             in_valid,
    input  logic             in_ready,
    input  logic [WIDTH-1:0] in_data,
    input  logic             out_valid,
    input  logic             out_ready,
    input  logic [WIDTH-1:0] out_data,
    output logic [CW-1:0]    count              // 按握手记录推算，队列里现在应当有几个数据
);
    logic             push, pop;
    logic             held;                     // 上一拍 out_valid 为 1 但没被取走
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
            a_ready:  assert (in_ready  == (count != CW'(DEPTH)));  // 没满就得肯收，满了就不许收
            a_valid:  assert (out_valid == (count != '0));          // 非空就得给数据，空了就不许给
            a_stable: assert (!held || (out_valid && out_data == held_data));   // 没被取走的数据不许变
        end
    end

`ifdef SVA
    // 同一条 a_stable 的“并发断言”写法：一行顶上面的两个寄存器加一条断言。
    // 商业仿真器和 Verilator 支持；Icarus Verilog 与 Yosys 自带的前端不支持。
    p_stable: assert property (@(posedge clk) disable iff (rst)
        out_valid && !out_ready |=> out_valid && $stable(out_data));
`endif

    // 这个输入只是为了让接口完整，检查器并不关心写进来的是什么
    logic unused;
    assign unused = &{1'b0, in_data};
endmodule
