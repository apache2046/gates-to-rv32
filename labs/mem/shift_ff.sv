// N 级移位寄存器：每次 en 为 1，所有数据一起往前挪一格
module shift_ff #(
    parameter int WIDTH = 8,
    parameter int N     = 256
) (
    input  logic             clk,
    input  logic             en,
    input  logic [WIDTH-1:0] din,
    output logic [WIDTH-1:0] dout
);
    logic [WIDTH-1:0] s [N];

    always_ff @(posedge clk) begin
        if (en) begin
            s[0] <= din;
            for (int i = 1; i < N; i++) s[i] <= s[i-1];
        end
    end

    assign dout = s[N-1];
endmodule
