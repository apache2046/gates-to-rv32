// 一块能用的 FPGA：16 个逻辑单元，8 个输入脚，8 个输出脚，632 个配置位。
// 用法和真的一样：rst 把配置全部清零；cfg_en 拉高，把位流一位一位移进来；cfg_en 落下，它就变成了你要的电路。
module mini_fpga (
    input  logic       clk,
    input  logic       rst,
    input  logic       cfg_en,
    input  logic       cfg_in,                  // 位流，从第 0 位开始
    input  logic [7:0] pin_in,
    output logic [7:0] pin_out
);
    localparam int N    = 16;                   // 逻辑单元的个数
    localparam int CELL = 37;                   // 每个单元的配置位
    localparam int BITS = N * CELL + 8 * 5;     // 最后 40 位：每个输出脚接哪一根线

    logic [BITS-1:0] cfg;
    always_ff @(posedge clk)
        if (rst)         cfg <= '0;
        else if (cfg_en) cfg <= {cfg_in, cfg[BITS-1:1]};

    logic        run;
    // 每个单元的输出都能接回任何单元的输入，所以图纸上到处是环；真的 FPGA 也是这样。环通不通，由配置决定
    /* verilator lint_off UNOPTFLAT */
    logic [31:0] net;                           // 0 – 15 各单元的输出，16 – 23 输入脚，24 – 31 恒为 0
    /* verilator lint_on UNOPTFLAT */
    assign run        = !rst && !cfg_en;
    assign net[31:16] = {8'd0, pin_in};

    for (genvar i = 0; i < N; i++) begin : g_cell
        mini_cell u_cell (.clk, .run, .cfg(cfg[i*CELL +: CELL]), .net, .out(net[i]));
    end
    for (genvar i = 0; i < 8; i++) begin : g_pin
        assign pin_out[i] = net[cfg[N*CELL + 5*i +: 5]];
    end
endmodule
