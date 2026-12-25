// 对照用：一个周期乘完。端口和 ../mulseq.sv 一样，里面就是一个 * 号，竖式的 N 行同时加。
module mulseq #(
    parameter int N = 16
) (
    input  logic           clk,
    input  logic           rst,
    input  logic           start,
    input  logic [N-1:0]   a,
    input  logic [N-1:0]   b,
    output logic           busy,
    output logic           done,
    output logic [2*N-1:0] p
);
    logic [N-1:0] x, y;
    logic         run;

    always_ff @(posedge clk) begin
        if (start) begin                    // 操作数先存一级，量到的才是乘法本身的延迟
            x <= a;
            y <= b;
        end
        run  <= start && !run && !rst;
        if (run) p <= {{N{1'b0}}, x} * {{N{1'b0}}, y};
        done <= run && !rst;
    end

    assign busy = run;
endmodule
