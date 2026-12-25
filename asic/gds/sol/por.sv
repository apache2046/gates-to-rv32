// 芯片上的复位：从引脚来。进来的时候马上生效，不用等时钟；放开的时候跟着时钟走。
module por (
    input  logic clk,
    input  logic rst_pin_n,         // 复位引脚，低有效：电源稳定以前，外面的电路一直把它拉在 0
    output logic rst
);
    logic [1:0] sync;

    always_ff @(posedge clk or negedge rst_pin_n)
        if (!rst_pin_n) sync <= 2'b00;
        else            sync <= {sync[0], 1'b1};

    assign rst = !sync[1];
endmodule
