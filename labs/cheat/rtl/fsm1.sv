// 同一个状态机，一段式，输出由触发器直接送出：每一拍的输出和 fsm2 完全一样，但不带毛刺
module fsm1 (
    input  logic clk,
    input  logic rst,
    input  logic go,
    input  logic last,
    output logic busy,
    output logic done
);
    typedef enum logic [1:0] {IDLE, RUN, DONE} state_t;
    state_t state;

    always_ff @(posedge clk) begin
        if (rst) begin
            state <= IDLE;
            busy  <= 1'b0;
            done  <= 1'b0;
        end else begin
            done <= 1'b0;                       // 先写默认值，下面需要时再改写：最后一次赋值算数
            case (state)
                IDLE: if (go) begin
                    state <= RUN;
                    busy  <= 1'b1;              // 要在“进入 RUN 的那个沿”就准备好，所以写在这里
                end
                RUN: if (last) begin
                    state <= DONE;
                    busy  <= 1'b0;
                    done  <= 1'b1;
                end
                default: state <= IDLE;         // DONE 只停一拍；非法编码也从这里回去
            endcase
        end
    end
endmodule
