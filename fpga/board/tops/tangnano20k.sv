// Tang Nano 20K（Gowin GW2AR-18，QN88 封装）。晶振 27 MHz，直接用。这块板子只装 first，整个系统没有做
module tangnano20k #(
    parameter bit SOC    = 1'b0,                    // 只是为了和另外两块板子用同一套命令
    parameter int CLK_HZ = 27_000_000
) (
    input  logic       clk,
    input  logic       key,                         // 按下为 1
    output logic       uart_tx,
    output logic [5:0] led                          // 低电平点亮
);
    logic rst, on;
    por   u_por (.clk, .locked(1'b1), .rst_btn(key), .rst);
    first #(.CLK_HZ(CLK_HZ)) u_first (.clk, .rst, .uart_tx, .led(on));
    assign led = {5'b11111, !on};
endmodule
