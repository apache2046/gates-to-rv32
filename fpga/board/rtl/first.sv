// 上板的第一个设计：灯每秒闪一下，串口每秒说一句话。没有处理器，没有存储器，哪里不对一眼就看得出来：
//   灯不亮             时钟、复位、电源、下载，四样里有一样不对
//   灯的快慢不对       时钟的频率写错了
//   灯对，没有字       收发两根线接反了，或者开错了串口
//   灯对，全是乱码     波特率不对
module first #(
    parameter int CLK_HZ = 12_000_000,
    parameter int BAUD   = 115_200
) (
    input  logic clk,
    input  logic rst,
    output logic uart_tx,
    output logic led
);
    localparam int DIV  = (CLK_HZ + BAUD / 2) / BAUD;                // 一位占几个周期，四舍五入
    localparam int HALF = CLK_HZ / 2;
    localparam int N    = 17;
    localparam logic [8*N-1:0] TEXT = "hello from fpga\015\012";     // 结尾是回车和换行

    logic [$clog2(HALF)-1:0] cnt;
    logic                    second;
    always_ff @(posedge clk) begin
        second <= 1'b0;
        if (rst) begin
            cnt <= '0;
            led <= 1'b0;
        end else if (cnt == $clog2(HALF)'(HALF - 1)) begin
            cnt    <= '0;
            led    <= !led;
            second <= !led;                                          // 灯刚亮的时候说话
        end else begin
            cnt <= cnt + 1'b1;
        end
    end

    // 一个字符 10 位：起始位 0，8 个数据位低位在前，停止位 1。送完的位置填 1，线就停在高电平
    logic [9:0]             shift;
    logic [3:0]             bits;
    logic [4:0]             chars;
    logic [8*N-1:0]         text;
    logic [$clog2(DIV)-1:0] tick;
    assign uart_tx = shift[0];
    always_ff @(posedge clk) begin
        if (rst) begin
            shift <= '1;
            bits  <= 4'd0;
            chars <= 5'd0;
            tick  <= '0;
        end else if (second) begin
            text  <= TEXT;
            chars <= 5'(N);
        end else if (bits != 4'd0) begin
            tick <= (tick == $clog2(DIV)'(DIV - 1)) ? '0 : tick + 1'b1;
            if (tick == $clog2(DIV)'(DIV - 1)) begin
                shift <= {1'b1, shift[9:1]};
                bits  <= bits - 4'd1;
            end
        end else if (chars != 5'd0) begin
            shift <= {1'b1, text[8*N-1 -: 8], 1'b0};
            text  <= text << 8;
            bits  <= 4'd10;
            chars <= chars - 5'd1;
        end
    end
endmodule
