// 音符发生器：相位累加 → 查正弦表 → 乘以音量 → PWM。加法、存储器、乘法、比较各有一个，正好用来看综合的每一步。
module tone (
    input  logic        clk,
    input  logic        rst,
    input  logic [15:0] step,                       // 每个周期相位走多少，决定音高
    input  logic [7:0]  volume,
    output logic        audio                       // 接一个 RC 滤波就能推动耳机
);
    logic [7:0] sine [256];
    initial for (int i = 0; i < 256; i++) sine[i] = 8'(128 + ((i < 128) ? (i * (128 - i)) / 33 : -((i - 128) * (256 - i)) / 33));   // 用抛物线近似

    logic [23:0] phase;
    logic [7:0]  sample, ramp;
    logic [15:0] scaled;
    always_ff @(posedge clk) begin
        if (rst) begin
            phase <= 24'd0;
            ramp  <= 8'd0;
        end else begin
            phase <= phase + 24'(step);
            ramp  <= ramp + 8'd1;
        end
        sample <= sine[phase[23:16]];
        scaled <= sample * volume;
        audio  <= (ramp < scaled[15:8]);
    end

    logic unused;
    assign unused = &{1'b0, scaled[7:0]};
endmodule
