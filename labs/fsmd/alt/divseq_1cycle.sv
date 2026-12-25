// 对照用：一个周期除完。端口和 ../divseq.sv 一样，里面就是一个 / 号和一个 % 号；除数为 0 时的结果也照同样的规矩。
module divseq #(
    parameter int N = 16
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         start,
    input  logic [N-1:0] a,
    input  logic [N-1:0] b,
    output logic         busy,
    output logic         done,
    output logic [N-1:0] q,
    output logic [N-1:0] r
);
    logic [N-1:0] x, y;
    logic         run;

    always_ff @(posedge clk) begin
        if (start) begin                    // 操作数先存一级，量到的才是除法本身的延迟
            x <= a;
            y <= b;
        end
        run <= start && !run && !rst;
        if (run) begin
            q <= (y == '0) ? '1 : x / y;
            r <= (y == '0) ? x  : x % y;
        end
        done <= run && !rst;
    end

    assign busy = run;
endmodule
