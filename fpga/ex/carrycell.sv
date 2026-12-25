// 迷你 FPGA 的逻辑单元，给它加上进位链。和 mini/mini_cell.sv 比，多了两个端口、一个配置位：
//   cfg[37]  1 = 真值表的第 3 号输入改接 cin，不再看那个选择器
//   cout     in[0]、in[1]、cin 三个里至少有两个 1。不查表，也不走普通的连线，直接交给下一个单元
module carrycell (
    input  logic        clk,
    input  logic        run,
    input  logic [37:0] cfg,
    input  logic [31:0] net,
    input  logic        cin,                    // 上一个单元的 cout；第一个单元接 0
    output logic        out,
    output logic        cout
);
    logic [3:0] in;
    logic       lut, q;

    always_comb
        for (int i = 0; i < 4; i++) in[i] = net[cfg[17 + 5*i +: 5]];
    assign lut = cfg[{2'b00, in}];
    assign cout = 1'b0;                         // 要改的地方不止这一行

    logic unused;
    assign unused = &{1'b0, cin, cfg[37]};

    always_ff @(posedge clk)
        if (!run) q <= 1'b0;
        else      q <= lut;

    assign out = run && (cfg[16] ? q : lut);
endmodule
