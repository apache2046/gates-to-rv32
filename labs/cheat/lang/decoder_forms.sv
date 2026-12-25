// 同一个 3 – 8 译码器的三种写法。功能一样，综合出来的大小不一样
module dec_shift (input logic en, input logic [2:0] idx, output logic [7:0] hot);
    assign hot = 8'(en) << idx;
endmodule

module dec_index (input logic en, input logic [2:0] idx, output logic [7:0] hot);
    always_comb begin
        hot      = '0;
        hot[idx] = en;
    end
endmodule

module dec_compare (input logic en, input logic [2:0] idx, output logic [7:0] hot);
    always_comb
        for (int i = 0; i < 8; i++) hot[i] = en && (idx == 3'(i));
endmodule
