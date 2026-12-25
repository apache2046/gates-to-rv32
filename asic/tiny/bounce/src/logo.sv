// 招牌上的字“RV32”，24 列 × 7 行的点阵，每个字母占 6 列（最后一列是空的）。就是一张真值表，不需要存储器。
module logo (
    input  logic [2:0] row,
    input  logic [4:0] col,
    output logic       dot
);
    logic [23:0] bits;

    always_comb begin
        case (row)                        // R      V      3      2
            3'd0:    bits = 24'b111100_100010_111110_011100;
            3'd1:    bits = 24'b100010_100010_000100_100010;
            3'd2:    bits = 24'b100010_100010_001000_000010;
            3'd3:    bits = 24'b111100_100010_000100_000100;
            3'd4:    bits = 24'b101000_100010_000010_001000;
            3'd5:    bits = 24'b100100_010100_100010_010000;
            3'd6:    bits = 24'b100010_001000_011100_111110;
            default: bits = 24'd0;
        endcase
    end

    assign dot = (col < 5'd24) && bits[5'd23 - col];
endmodule
