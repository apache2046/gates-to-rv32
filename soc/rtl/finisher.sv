// 关机口：只有仿真里有用。程序往 0x0010_0000 写一个字，告诉外面“跑完了”。
//   低 16 位  0x5555  正常结束        0x3333  出错，高 16 位是错误代码        0x7777  请求重启
// 记住第一次写进来的结果，直到复位。读出来是 0。
module finisher (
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
    // 给测试台
    output logic        halt,
    output logic [15:0] code,               // 0 = 正常
    output logic        reboot
);
    logic wr;
    assign prdata  = 32'd0;
    assign pready  = 1'b1;
    assign pslverr = 1'b0;
    assign wr      = psel && penable && pwrite && (pstrb == 4'hf) && (paddr[11:2] == 10'd0);

    always_ff @(posedge clk) begin
        if (rst) begin
            halt   <= 1'b0;
            code   <= 16'd0;
            reboot <= 1'b0;
        end else if (wr && !halt) begin
            case (pwdata[15:0])
                16'h5555: halt <= 1'b1;
                16'h7777: {halt, reboot} <= 2'b11;
                16'h3333: begin
                    halt <= 1'b1;
                    code <= (pwdata[31:16] == 16'd0) ? 16'd1 : pwdata[31:16];
                end
                default: ;
            endcase
        end
    end

    logic unused;
    assign unused = &{1'b0, paddr[31:12], paddr[1:0]};
endmodule
