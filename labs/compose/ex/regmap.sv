// 练习 regmap：一个控制寄存器。CPU 写进 32 位，电路按名字用其中的字段。
// 手册里的表（从低位往高位列）：
//   位       名字       含义
//   0        enable     总开关
//   1        irq_en     到点要不要通知 CPU
//   3:2      mode       ONCE / REPEAT / PWM / GATED
//   7:4      保留       写什么都不管，读出来是 0
//   15:8     prescale   预分频
//   31:16    limit      数到几
// 要补的是包里的 ctrl_t，还有下面标着“补”的两处。不许出现 wdata[15:8] 这样的数字切片。
package regmap_pkg;
    typedef enum logic [1:0] {ONCE, REPEAT, PWM, GATED} mode_t;

    typedef struct packed {                 // 补：现在字段不全，次序也没有想过
        logic        enable;
        logic [30:0] rest;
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
        if (rst)     ctrl <= '0;
        else if (wr) ctrl <= regmap_pkg::ctrl_t'(wdata);        // 补：保留位要一直是 0
    end

    assign rdata    = ctrl;
    assign enable   = ctrl.enable;
    assign irq_en   = 1'b0;                 // 补：下面四个也从 ctrl 里取
    assign mode     = regmap_pkg::ONCE;
    assign prescale = 8'd0;
    assign limit    = 16'd0;
endmodule
