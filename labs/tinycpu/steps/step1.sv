// 第一步，取指：PC 每个周期加 1，ROM 就一条接一条地把指令送进来
module tinycpu (
    input  logic       clk,
    input  logic       rst,
    output logic [3:0] pc,          // 程序计数器：现在执行第几条
    input  logic [7:0] insn,        // ROM 里的这一条
    output logic       out_valid,
    output logic [7:0] out_data
);
    // PC：每个时钟沿换成“下一个 PC”
    logic [3:0] pc_next;
    always_ff @(posedge clk) begin
        if (rst) pc <= 4'd0;
        else     pc <= pc_next;
    end

    // 输出口：第四步再做，先接成 0
    assign out_valid = 1'b0;
    assign out_data  = 8'd0;

    // 下一个 PC：下一条
    assign pc_next = pc + 4'd1;
endmodule
