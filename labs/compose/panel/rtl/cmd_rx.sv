// 把串口收到的字节两个两个拼成命令。有一个字节没收好，就连同它的另一半一起扔掉，从下一个字节重新开始拼。
module cmd_rx (
    input  logic            clk,
    input  logic            rst,
    // 字节这一头
    input  logic            byte_valid,
    output logic            byte_ready,
    input  logic [7:0]      byte_data,
    input  logic            byte_bad,           // 高一个周期：刚才有一个字节传坏了，或者来不及取
    // 命令那一头
    output logic            cmd_valid,
    input  logic            cmd_ready,
    output panel_pkg::cmd_t cmd
);
    logic       have_first;                     // 前一半已经到了
    logic [7:0] first;

    assign byte_ready = !have_first || cmd_ready;
    assign cmd_valid  = have_first && byte_valid;
    assign cmd        = panel_pkg::cmd_t'({first, byte_data});

    always_ff @(posedge clk) begin
        if (rst || byte_bad)               have_first <= 1'b0;
        else if (byte_valid && byte_ready) have_first <= !have_first;
    end

    always_ff @(posedge clk) begin
        if (byte_valid && !have_first) first <= byte_data;
    end
endmodule
