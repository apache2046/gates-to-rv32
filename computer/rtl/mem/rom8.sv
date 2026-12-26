// 一个字节宽的 ROM，同步读：字库、键盘的对照表。内容在综合的时候就定了：FPGA 上装在块 RAM 里，芯片上变成一堆门。
module rom8 #(
    parameter int DEPTH = 2048,
    parameter     INIT  = ""               // $readmemh，每行一个字节，要写满：没有写到的地方 Yosys 会当成“随便什么”
) (
    input  logic                     clk,
    input  logic [$clog2(DEPTH)-1:0] addr,
    output logic [7:0]               data
);
    logic [7:0] mem [0:DEPTH-1];
    initial if (INIT != "") $readmemh(INIT, mem);
    always_ff @(posedge clk) data <= mem[addr];
endmodule
