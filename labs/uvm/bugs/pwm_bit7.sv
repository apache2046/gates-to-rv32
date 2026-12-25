// 有错的 pwm，错误 乙：由 pwm.sv 改了一处得到。错在哪里，先自己找。
// 脉宽调制器（练习 regs 的被测电路）。总线和倒计时器 tmr 的一模一样，应答也晚一个周期。
//
//   地址   名字     访问        复位值        含义
//   0x00   CTRL     读写        0             [0] EN 开始输出  [1] INV 输出取反
//   0x04   PERIOD   读写        0x0000_00FF   [7:0] 输出的一个循环长 PERIOD + 1 个时钟周期
//   0x08   DUTY     读写        0x0000_0080   [7:0] 每个循环的前 DUTY 个时钟周期输出 1
//   0x0C   FLAGS    写 1 清零   0             [0] WRAP 每走完一个循环，硬件置 1
//   0x10   ID       只读        0x5057_4D01   固定不变
module pwm (
    input  logic        clk,
    input  logic        rst,
    input  logic        req_valid,
    output logic        req_ready,
    input  logic        req_write,
    input  logic [4:0]  req_addr,
    input  logic [31:0] req_wdata,
    output logic        rsp_valid,
    output logic [31:0] rsp_rdata,
    output logic        irq                       // 波形输出，借用总线接口里的这根线
);
    logic       en, inv, wrap;
    logic [7:0] period, duty, n;
    logic       fire, wr, last;
    logic [2:0] sel;

    assign req_ready = !rsp_valid;
    assign fire      = req_valid && req_ready;
    assign wr        = fire && req_write;
    assign sel       = req_addr[4:2];
    assign last      = en && (n >= period);

    always_ff @(posedge clk) begin
        if (rst) begin
            en     <= 1'b0;
            inv    <= 1'b0;
            wrap   <= 1'b0;
            period <= 8'hFF;
            duty   <= 8'h80;
            n      <= 8'd0;
        end else begin
            n <= (!en || last) ? 8'd0 : n + 8'd1;
            if (wr && sel == 3'd0) {inv, en} <= req_wdata[1:0];
            if (wr && sel == 3'd1) period <= {period[7], req_wdata[6:0]};
            if (wr && sel == 3'd2) duty   <= req_wdata[7:0];
            if (last)                                   wrap <= 1'b1;
            else if (wr && sel == 3'd3 && req_wdata[0]) wrap <= 1'b0;
        end
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            rsp_valid <= 1'b0;
            rsp_rdata <= 32'd0;
        end else begin
            rsp_valid <= fire;
            rsp_rdata <= 32'd0;
            if (fire && !req_write) begin
                case (sel)
                    3'd0:    rsp_rdata <= {30'd0, inv, en};
                    3'd1:    rsp_rdata <= {24'd0, period};
                    3'd2:    rsp_rdata <= {24'd0, duty};
                    3'd3:    rsp_rdata <= {31'd0, wrap};
                    3'd4:    rsp_rdata <= 32'h5057_4D01;
                    default: rsp_rdata <= 32'd0;
                endcase
            end
        end
    end

    assign irq = (en && n < duty) ^ inv;

    logic unused;                                 // 用不到的地址位和数据位
    assign unused = &{1'b0, req_addr[1:0], req_wdata[31:8]};
endmodule
