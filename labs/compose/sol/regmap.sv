// 练习 regmap 的参考答案
package regmap_pkg;
    typedef enum logic [1:0] {ONCE, REPEAT, PWM, GATED} mode_t;

    // 手册从低位往高位列，结构体先写的在高位：把表倒过来抄
    typedef struct packed {
        logic [15:0] limit;                 // 31:16
        logic [7:0]  prescale;              // 15:8
        logic [3:0]  rsvd;                  // 7:4    保留也要占着位置
        mode_t       mode;                  // 3:2
        logic        irq_en;                // 1
        logic        enable;                // 0
    } ctrl_t;
endpackage

module regmap (
    input  logic              clk,
    input  logic              rst,
    input  logic              wr,
    input  logic [31:0]       wdata,
    output logic [31:0]       rdata,
    output logic              enable,
    output logic              irq_en,
    output regmap_pkg::mode_t mode,
    output logic [7:0]        prescale,
    output logic [15:0]       limit
);
    regmap_pkg::ctrl_t ctrl;

    always_ff @(posedge clk) begin
        if (rst) begin
            ctrl <= '0;
        end else if (wr) begin
            ctrl      <= regmap_pkg::ctrl_t'(wdata);
            ctrl.rsvd <= 4'd0;              // 后写的赋值生效
        end
    end

    assign rdata    = ctrl;
    assign enable   = ctrl.enable;
    assign irq_en   = ctrl.irq_en;
    assign mode     = ctrl.mode;
    assign prescale = ctrl.prescale;
    assign limit    = ctrl.limit;
endmodule
