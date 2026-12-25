// 小风扇：盖子打开就停转并鸣叫；盖着的时候按档位转，只要在转灯就亮
module fan (
    input  logic       open,     // 盖子开着
    input  logic [1:0] mode,     // 0 关，1 低速，2 高速，3 自动
    input  logic       hot,      // 温度高
    output logic [1:0] speed,    // 0 停，1 低速，2 高速
    output logic       beep,
    output logic       lamp
);
    always_comb begin
        speed = 2'd0;                              // 默认：停转，不叫
        beep  = 1'b0;
        if (open) begin
            beep = 1'b1;
        end else begin
            case (mode)
                2'd1:    speed = 2'd1;
                2'd2:    speed = 2'd2;
                2'd3:    speed = hot ? 2'd2 : 2'd1;
                default: speed = 2'd0;
            endcase
        end
        lamp = (speed != 2'd0);                    // speed 已经定下来了，才轮到它
    end
endmodule
