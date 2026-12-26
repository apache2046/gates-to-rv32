// 两个 74 系列芯片的模型。引脚号抄自数据手册，不看原理图：图上接错了，这里才会露馅。
// 模型要严：电源没有接好、输入悬空、时钟不是干净的 0 和 1，输出一律是 x，不替人圆场。
`timescale 1ns / 1ps

// 施密特触发缓冲器 74LVC1G17，SOT-23-5
module ic_74LVC1G17 (
    inout wire p1,       // 空
    inout wire p2,       // A
    inout wire p3,       // GND
    inout wire p4,       // Y
    inout wire p5        // VCC
);
    wire power = (p5 === 1'b1) && (p3 === 1'b0);
    assign #4 p4 = (power && !$isunknown(p2)) ? p2 : 1'bx;
endmodule

// 四位同步计数器 74HC163，SOIC-16：清零和置数都要等时钟沿
module ic_74HC163 (
    inout wire p1,       // MR#  清零
    inout wire p2,       // CP   时钟，上升沿
    inout wire p3,       // D0
    inout wire p4,       // D1
    inout wire p5,       // D2
    inout wire p6,       // D3
    inout wire p7,       // CEP  使能
    inout wire p8,       // GND
    inout wire p9,       // PE#  置数
    inout wire p10,      // CET  使能
    inout wire p11,      // Q3
    inout wire p12,      // Q2
    inout wire p13,      // Q1
    inout wire p14,      // Q0
    inout wire p15,      // TC   数到 15
    inout wire p16       // VCC
);
    wire        power = (p16 === 1'b1) && (p8 === 1'b0);
    wire        go    = p7 & p10;
    logic [3:0] q;                                              // 刚上电时不知道是几，要先清零
    always @(posedge p2) begin                                  // 从 0 变成 x 也算 posedge，所以要再问一句
        if      (p2 !== 1'b1 || $isunknown({p1, p9, go})) q <= #15 4'bx;
        else if (!p1)                                     q <= #15 4'd0;
        else if (!p9)                                     q <= #15 {p6, p5, p4, p3};
        else if (go)                                      q <= #15 q + 4'd1;
    end
    assign {p11, p12, p13, p14} = power ? q : 4'bx;
    assign p15 = power ? (&q & p10) : 1'bx;
endmodule
