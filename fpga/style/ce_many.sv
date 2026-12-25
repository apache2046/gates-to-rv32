// N 只触发器，每只有自己的使能：地址指到谁，谁才更新。就是一块“每次写一位”的存储器，只是全部内容同时看得见。
module ce_many #(
    parameter int N = 200
) (
    input  logic                 clk,
    input  logic                 we,
    input  logic [$clog2(N)-1:0] addr,
    input  logic                 d,
    output logic                 y                 // 全部内容异或起来，免得被当成没有用的东西删掉
);
    logic [N-1:0] r;
    always_ff @(posedge clk)
        for (int i = 0; i < N; i++)
            if (we && addr == $clog2(N)'(i)) r[i] <= d;
    assign y = ^r;
endmodule
