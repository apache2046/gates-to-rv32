// 声音：一路 PWM。它就是 soc/rtl/pwm.sv 的第 0 路，寄存器的地址和含义都一样，只是窄一些、少几样：
//   0x00  CTRL    第 0 位 EN（没有中断）          0x08  PERIOD  18 位，一圈是 PERIOD + 1 个时钟周期
//   0x10  IP      第 0 位：走完过一圈；写 1 清掉    0x20  DUTY0   18 位，计数小于它的时候输出 1
// 没有分频器，也没有另外三路。UP5K 只有 5 280 个逻辑单元，那三路没有引脚可接，却要占掉四百多个。
// 18 位够低：12.5 MHz ÷ 2^18 = 48 Hz。PERIOD、DUTY0 写进去以后等这一圈走完才换上，换音符的时候就没有咔嗒声。
module sound (
    input  logic        clk,
    input  logic        rst,
    // APB
    input  logic        psel,
    input  logic        penable,
    input  logic        pwrite,
    input  logic [31:0] paddr,
    input  logic [31:0] pwdata,
    input  logic [3:0]  pstrb,
    output logic [31:0] prdata,
    output logic        pready,
    output logic        pslverr,
    output logic        out
);
    logic        wr, en, ip, wrap;
    logic [17:0] want_period, period, want_duty, duty, count;
    assign pready  = 1'b1;
    assign pslverr = 1'b0;
    assign wr      = psel && penable && pwrite && (pstrb == 4'hf);
    assign wrap    = en && (count == period);
    assign prdata  = {31'd0, (paddr[4:2] == 3'd4) ? ip : (paddr[5:2] == 4'd0) && en};

    always_ff @(posedge clk) begin
        if (wr && paddr[5:2] == 4'd0) en          <= pwdata[0];
        if (wr && paddr[5:2] == 4'd2) want_period <= pwdata[17:0];
        if (wr && paddr[5:2] == 4'd8) want_duty   <= pwdata[17:0];
        if (wrap)                                         ip <= 1'b1;
        else if (wr && paddr[5:2] == 4'd4 && pwdata[0])   ip <= 1'b0;
        count <= (!en || wrap) ? 18'd0 : count + 18'd1;
        if (!en || wrap) begin                               // 只在两圈之间换
            period <= want_period;
            duty   <= want_duty;
        end
        out <= en && (count < duty);
        if (rst) begin
            en          <= 1'b0;
            ip          <= 1'b0;
            want_period <= '1;
            want_duty   <= '0;
            out         <= 1'b0;
        end
    end

    logic unused;
    assign unused = &{1'b0, paddr[31:6], paddr[1:0], pwdata[31:18]};
endmodule
