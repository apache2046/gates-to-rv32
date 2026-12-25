// 丢掉低 D 位，三种舍入办法
module round3 #(
    parameter int W = 16,                       // 原来几位
    parameter int D = 4                         // 丢几位
) (
    input  logic [W-1:0] x,
    output logic [W-D:0] trunc, half_up, half_even      // 多一位：舍入可能进位
);
    logic [W-D:0] keep;
    logic [D-1:0] drop, tie;

    assign keep = {1'b0, x[W-1:D]};
    assign drop = x[D-1:0];
    assign tie  = {1'b1, {(D-1){1'b0}}};        // 正好一半：最高位是 1，后面全是 0

    assign trunc     = keep;
    assign half_up   = (drop >= tie) ? keep + 1'b1 : keep;
    assign half_even = (drop > tie || (drop == tie && keep[0])) ? keep + 1'b1 : keep;
endmodule
