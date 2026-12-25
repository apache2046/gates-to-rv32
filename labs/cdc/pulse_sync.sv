// 脉冲同步器：clk_a 域里一个周期宽的脉冲，变成 clk_b 域里一个周期宽的脉冲。
// 办法：不送脉冲本身，送“电平翻了一次”。电平会一直保持，对面的时钟再慢也看得见。
// 要求：相邻两个脉冲要隔开得比 clk_b 的一个周期长，工程上按两到三个周期留。
module pulse_sync (
    input  logic clk_a,
    input  logic rst_a,
    input  logic pulse_a,
    input  logic clk_b,
    input  logic rst_b,
    output logic pulse_b
);
    logic tog_a, tog_b, tog_b_q;

    always_ff @(posedge clk_a) begin
        if (rst_a)        tog_a <= 1'b0;
        else if (pulse_a) tog_a <= ~tog_a;          // 来一个脉冲，电平翻一次
    end

    sync2 u_sync (.clk(clk_b), .d(tog_a), .q(tog_b));

    always_ff @(posedge clk_b) begin
        if (rst_b) tog_b_q <= 1'b0;
        else       tog_b_q <= tog_b;
    end

    assign pulse_b = !rst_b && (tog_b != tog_b_q);  // 电平和上个周期不一样：对面来过一个脉冲
endmodule
