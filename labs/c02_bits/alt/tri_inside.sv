// 把同样的三态总线放在芯片内部（bus 不再是引脚）：两个数据源轮流往一根内部的线上送。
module tri_inside (
    input  logic a,
    input  logic b,
    input  logic sel,           // 0：a 说话；1：b 说话
    output logic y
);
    wire bus;
    assign bus = !sel ? a : 1'bz;
    assign bus =  sel ? b : 1'bz;
    assign y   = bus;
endmodule
