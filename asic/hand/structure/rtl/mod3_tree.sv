// 余数：两个余数合成一个，四层的树
module mod3 (
    input  logic [31:0] x,
    output logic [1:0]  r
);
    // 0、1、2 三种值；a + b 超过 2 就减 3
    function automatic logic [1:0] add(input logic [1:0] a, input logic [1:0] b);
        case ({a, b})
            4'b00_00, 4'b01_10, 4'b10_01: add = 2'd0;
            4'b00_01, 4'b01_00, 4'b10_10: add = 2'd1;
            4'b00_10, 4'b10_00, 4'b01_01: add = 2'd2;
            default:                      add = 'x;      // 3 不会出现
        endcase
    endfunction
    logic [1:0] n [31];                    // n[15] – n[30] 是叶子，n[0] 是根
    always_comb begin
        for (int i = 0; i < 16; i++) n[15 + i] = (x[2*i +: 2] == 2'd3) ? 2'd0 : x[2*i +: 2];
        for (int i = 14; i >= 0; i--) n[i] = add(n[2*i + 1], n[2*i + 2]);
    end
    assign r = n[0];
endmodule
