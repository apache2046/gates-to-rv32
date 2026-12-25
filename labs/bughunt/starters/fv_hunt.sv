// 形式验证的起步骨架。想用它，就把 hunt.sby 和这个文件一起拷进 ex/bughunt/，在那里接着写。
// 这里没有激励：全部输入都是顶层的端口，由求解器去挑。你要写的是“什么算对”。
module fv_hunt (
    input logic        clk,
    input logic        rst,
    input logic        we,
    input logic [2:0]  addr,
    input logic [15:0] wdata,
    input logic        cap
);
    logic [15:0] rdata;
    logic        pwm, irq;

    ptimer dut (.clk(clk), .rst(rst), .we(we), .addr(addr), .wdata(wdata),
                .rdata(rdata), .cap(cap), .pwm(pwm), .irq(irq));

    // 第一个时钟沿必须复位；以后 rst 随便，再复位一次也行
    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always_comb if (!started) assume (rst);

    // 例子：给 PERIOD 记一份副本。软件写什么它就记什么，读出来必须和它一样
    logic [15:0] want_period;
    always_ff @(posedge clk) begin
        if (rst)                       want_period <= 16'hFFFF;
        else if (we && addr == 3'd2)   want_period <= wdata;
    end
    always_comb if (started && addr == 3'd2) a_period: assert (rdata == want_period);

    // 例子：没有定义的地址读出 0
    always_comb if (started && addr == 3'd7) a_none: assert (rdata == 16'd0);

    // 接着给别的寄存器也各记一份。COUNT 的那份要会数数，FLAG 的那份要会置位：
    // 写着写着，就是一个参考模型
endmodule
