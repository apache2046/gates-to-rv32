// 上电复位。FPGA 装完配置的那一刻，时钟可能还没有稳，PLL 可能还没有锁定，按键可能正被按着；
// 这个模块等它们都好了，再数满 2^BITS 个周期，才松开复位。松开的那一下和时钟同步。
module por #(
    parameter int BITS = 12                     // 25 MHz 时 4096 个周期 ≈ 0.16 毫秒
) (
    input  logic clk,
    input  logic locked,                        // 和 clk 没有固定关系
    input  logic rst_btn,                       // 和 clk 没有固定关系
    output logic rst
);
    // 初值写在声明里：FPGA 装配置时会把每只触发器设成指定的初值。芯片上没有这个机会，那里要有真正的复位引脚
    // （静态检查劝你改用复位。可这里正是产生复位的地方，没有别人能复位它）
    /* verilator lint_off PROCASSINIT */
    logic [1:0]      ok  = 2'b00;               // 两级同步器
    logic [BITS-1:0] cnt = '0;
    logic            go  = 1'b0;
    /* verilator lint_on PROCASSINIT */
    always_ff @(posedge clk) begin
        ok <= {ok[0], locked && !rst_btn};
        if (!ok[1]) begin
            cnt <= '0;
            go  <= 1'b0;
        end else if (!go) begin
            cnt <= cnt + 1'b1;
            go  <= &cnt;
        end
    end
    assign rst = !go;
endmodule
