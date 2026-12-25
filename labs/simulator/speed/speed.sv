// 量仿真速度用的负载：N 路，每路一个 32 位的 LFSR（伪随机数）加一个 32 位累加器，共 64 × N 只触发器。
// en 为 1 时每个周期全部寄存器都在变，为 0 时一个也不变
module lane #(
    parameter int SEED = 1
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        en,
    output logic [31:0] acc
);
    logic [31:0] lfsr;

    always_ff @(posedge clk) begin
        if (rst) begin
            lfsr <= 32'(SEED);
            acc  <= '0;
        end else if (en) begin
            lfsr <= {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]};
            acc  <= acc + lfsr;
        end
    end
endmodule

module speed #(
    parameter int N = 16
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        en,
    output logic [31:0] sum
);
    logic [31:0] acc [N];

    for (genvar g = 0; g < N; g++) begin : lanes
        lane #(.SEED(g + 1)) u (.clk(clk), .rst(rst), .en(en), .acc(acc[g]));
    end

    always_comb begin
        sum = '0;
        for (int i = 0; i < N; i++) sum = sum ^ acc[i];
    end
endmodule
