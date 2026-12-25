// 练习：正弦发生器。rom 里存着一个周期的 256 个采样，phase 是现在走到了第几个。
//   · 每个时钟周期，phase 加上 step（加过 255 自然绕回 0）；复位时 phase 清零
//   · sample 等于 rom[phase]，同步读：这个沿看到 phase，沿之后给出数据
//   · 综合之后 rom 要落在块 RAM 里
module sine (
    input  logic       clk,
    input  logic       rst,
    input  logic [7:0] step,
    output logic [7:0] sample
);
    logic [7:0] rom [256];
    logic [7:0] phase;

    // 这里还缺一句：把 ex/sine.hex 装进 rom

    always_ff @(posedge clk) begin
        if (rst) phase <= '0;
        else     phase <= phase + 1'b1;          // 要改：每次走 step 步
    end

    assign sample = rom[phase];                  // 要改：这是异步读
endmodule
