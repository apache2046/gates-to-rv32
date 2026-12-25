// 2048 个字的存储器，只说了前六个字是什么，其余的没有定义。FULL：先把整块清零；LOAD：那六个字从文件里装
module short_rom (
    input  logic        clk,
    input  logic [10:0] a,
    output logic [1:0]  q
);
    (* rom_style = "block" *) logic [1:0] mem [2048];
    initial begin
`ifdef FULL
        for (int i = 0; i < 2048; i++) mem[i] = 2'd0;
`endif
`ifdef LOAD
        $readmemh("short_rom.hex", mem);
`else
        for (int i = 0; i < 6; i++) mem[i] = 2'(i % 3 + 1);
`endif
    end
    always_ff @(posedge clk) q <= mem[a];
endmodule
