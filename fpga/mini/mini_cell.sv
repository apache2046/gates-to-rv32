// 一个逻辑单元：四个输入选择器，一张 16 格的真值表，一只触发器。做什么全由 37 个配置位决定：
//   cfg[15:0]   真值表。四个输入拼成的数是几，就输出第几位
//   cfg[16]     1 = 结果经过触发器再送出去，0 = 直接送出去
//   cfg[21:17]  输入 0 接哪一根线；再往上每 5 位依次管输入 1、2、3
module mini_cell (
    input  logic        clk,
    input  logic        run,                    // 0 = 配置还没有装完，先安静地待着
    input  logic [36:0] cfg,
    input  logic [31:0] net,                    // 芯片里能接的 32 根线
    output logic        out
);
    logic [3:0] in;
    logic       lut, q;

    always_comb
        for (int i = 0; i < 4; i++) in[i] = net[cfg[17 + 5*i +: 5]];
    assign lut = cfg[{2'b00, in}];              // 查表：没有门，只有一次选择

    always_ff @(posedge clk)
        if (!run) q <= 1'b0;
        else      q <= lut;

    assign out = run && (cfg[16] ? q : lut);
endmodule
