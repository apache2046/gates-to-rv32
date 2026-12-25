// 参考答案：正弦发生器
module sine (
    input  logic       clk,
    input  logic       rst,
    input  logic [7:0] step,
    output logic [7:0] sample
);
    logic [7:0] rom [256];
    logic [7:0] phase;

    initial $readmemh("ex/sine.hex", rom);

    always_ff @(posedge clk) begin
        if (rst) phase <= '0;
        else     phase <= phase + step;
    end

    always_ff @(posedge clk) sample <= rom[phase];
endmodule
