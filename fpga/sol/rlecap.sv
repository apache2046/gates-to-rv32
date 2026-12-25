// 压缩采样：大部分信号大部分时间不动。不要每个周期都记一个样本，只记“这个值连着出现了几个周期”，
// 同样大的 RAM 就能录得长得多。
//   en = 1 的每个周期，d 是一个样本。一段一模一样的样本合成一项 {count, value}，count 是 1 – 255
//   一段超过 255 个，就拆成几项。en 从 1 变 0：手里没有送完的那一项也要送出去
//   复位以后从头开始：手里没有送完的那一项作废
//   输出可以比输入晚几个周期，但是次序不能乱，每个样本都要算到。en 落下以后 8 个周期之内送完
module rlecap (
    input  logic        clk,
    input  logic        rst,
    input  logic        en,
    input  logic [31:0] d,
    output logic        valid,                  // 这个周期送出一项
    output logic [31:0] value,
    output logic [7:0]  count
);
    logic        have;                          // 手里有一段还没有送出去
    logic [31:0] cur;
    logic [7:0]  run;
    logic        same;
    assign same = en && have && (d == cur) && (run != 8'd255);

    always_ff @(posedge clk) begin
        valid <= 1'b0;
        if (rst) begin
            have <= 1'b0;
        end else begin
            if (have && !same) begin            // 值变了、数满了，或者不记了：送出去
                valid <= 1'b1;
                value <= cur;
                count <= run;
            end
            if (same) begin
                run <= run + 8'd1;
            end else begin
                have <= en;
                cur  <= d;
                run  <= 8'd1;
            end
        end
    end
endmodule
