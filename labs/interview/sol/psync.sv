// psync 的参考答案：不送脉冲，送“电平翻了一次”
module psync (
    input  logic clk_a,
    input  logic rst_a,
    input  logic pulse_a,
    input  logic clk_b,
    input  logic rst_b,
    output logic pulse_b
);
    logic tog;                           // 来一个脉冲翻一次，翻过去就一直停在那里，对面再慢也看得见
    always_ff @(posedge clk_a) begin
        if (rst_a)        tog <= 1'b0;
        else if (pulse_a) tog <= !tog;
    end

    logic m, s, s_prev;                  // m、s 是两级同步器；s_prev 是上一个周期的 s
    always_ff @(posedge clk_b) begin
        if (rst_b) begin
            m      <= 1'b0;
            s      <= 1'b0;
            s_prev <= 1'b0;
        end else begin
            m      <= tog;
            s      <= m;
            s_prev <= s;
        end
    end

    assign pulse_b = (s != s_prev);      // 和上一个周期不一样：对面来过一个脉冲
endmodule
