// 640×480、每秒 60 幅的节拍：一个周期一个像素，从左到右、从上到下数过去。
//             画面    前沿   同步   后沿   一共
//   横向      640     16     96     48     800 个周期
//   竖向      480     10      2     33     525 行
module vga (
    input  logic       clk,
    input  logic       rst,
    output logic [9:0] x,          // 0 – 799，小于 640 时在画面里
    output logic [9:0] y,          // 0 – 524，小于 480 时在画面里
    output logic       visible,
    output logic       hsync,      // 两个同步信号都是低有效
    output logic       vsync
);
    logic last_x, last_y;
    assign last_x = (x == 10'd799);
    assign last_y = (y == 10'd524);

    always_ff @(posedge clk) begin
        if (rst) begin
            x <= 10'd0;
            y <= 10'd0;
        end else begin
            x <= last_x ? 10'd0 : x + 10'd1;
            if (last_x) y <= last_y ? 10'd0 : y + 10'd1;
        end
    end

    assign visible = (x < 10'd640) && (y < 10'd480);
    assign hsync   = !(x >= 10'd656 && x < 10'd752);
    assign vsync   = !(y >= 10'd490 && y < 10'd492);
endmodule
