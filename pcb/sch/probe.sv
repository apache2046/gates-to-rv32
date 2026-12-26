// 装进 U1 的小设计，专门用来试板子：和两片存储器各说一句话，问它们是谁，把答案从串口送出去，再点一只灯。
// 真的小电脑（computer/rtl/g1_fpga.sv）端口和它一样，可是整块板仿真一次要几分钟；这一个只要几秒。
`timescale 1ns/1ps
module g1_fpga (
    input  wire CLK25, UART_RX,
    output wire UART_TX, QSPI_SCK, FLASH_CS_N, PSRAM_CS_N, SD_CS_N, SD_SCK, SD_MOSI, AUDIO, VGA_HS, VGA_VS,
    inout  wire QSPI_IO0, QSPI_IO1, QSPI_IO2, QSPI_IO3, PS2_CLK, PS2_DAT, EXT0, EXT1, EXT2, EXT3, EXT4, EXT5,
    input  wire SD_MISO, BTN_UP_N, BTN_DOWN_N, BTN_LEFT_N, BTN_RIGHT_N, BTN_A_N,
    output wire LED_R_N, LED_G_N, LED_B_N, VGA_R1, VGA_R0, VGA_G1, VGA_G0, VGA_B1, VGA_B0
);
    // 要说的话：{选谁, 说完放开片选, 收到的字节留下, 送出的字节}。选谁：1 是 flash，2 是 PSRAM
    localparam int N = 14;
    localparam logic [11:0] TALK [0:N-1] = '{
        {2'd1, 2'b10, 8'hab},                                                                              // 叫醒 flash
        {2'd1, 2'b00, 8'h9f}, {2'd1, 2'b01, 8'h00}, {2'd1, 2'b01, 8'h00}, {2'd1, 2'b11, 8'h00},            // 问它是谁：三个字节
        {2'd2, 2'b10, 8'h66}, {2'd2, 2'b10, 8'h99},                                                        // PSRAM 要先复位
        {2'd2, 2'b00, 8'h9f}, {2'd2, 2'b00, 8'h00}, {2'd2, 2'b00, 8'h00}, {2'd2, 2'b00, 8'h00},            // 命令和三个字节的地址
        {2'd2, 2'b01, 8'h00}, {2'd2, 2'b11, 8'h00}, {2'd0, 2'b10, 8'h00}};
    localparam logic [39:0] WANT = 40'hef4018_0d5d;                                                        // 华邦 W25Q128JV，AP Memory

    logic [12:0] rest = 13'd8191;                                    // 先安静 0.33 ms：PSRAM 要时钟低、片选高，连着 150 µs
    logic [3:0]  k = 4'd0;                                           // 第几个字节
    logic [4:0]  phase = 5'd0;                                       // 一个字节 8 位，每位两拍
    logic [39:0] ids = 40'd0;
    logic [1:0]  who = 2'd0;
    logic        done = 1'b0, sck = 1'b0;                            // sck 直接从触发器出去：当时钟用的线不能有毛刺
    wire  [11:0] now = TALK[k];
    always_ff @(posedge CLK25) begin
        if (rest != 13'd0) begin
            rest <= rest - 13'd1;
            if (rest == 13'd1 && !done) who <= now[11:10];
        end else if (!done) begin
            phase <= phase + 5'd1;
            sck   <= !phase[0] && phase < 5'd16;
            if (phase[0] && phase < 5'd16 && now[8]) ids <= {ids[38:0], QSPI_IO1};                         // 时钟高的那一拍末尾采样
            if (phase == 5'd17) begin
                phase <= 5'd0;
                k     <= k + 4'd1;
                if (now[9]) begin                                    // 放开片选，歇 5 µs
                    who  <= 2'd0;
                    rest <= 13'd125;
                end
                if (k == 4'(N - 1)) done <= 1'b1;
            end
        end
    end
    assign QSPI_SCK   = sck;
    assign QSPI_IO0   = now[3'd7 - phase[3:1]];
    assign FLASH_CS_N = !(who == 2'd1);
    assign PSRAM_CS_N = !(who == 2'd2);
    assign {QSPI_IO2, QSPI_IO3} = 2'b11;

    // 灯：绿是两片都对，红是 flash 不对，蓝是 PSRAM 不对
    assign LED_G_N = !(done && ids == WANT);
    assign LED_R_N = !(done && ids[39:16] != WANT[39:16]);
    assign LED_B_N = !(done && ids[15:0] != WANT[15:0]);
    // 屏幕三种颜色全亮，看电阻凑出来的电压
    assign {VGA_R1, VGA_R0, VGA_G1, VGA_G0, VGA_B1, VGA_B0} = 6'b11_11_11;

    // 串口：38400，把 ids 的十个十六进制数字送出去，再送一个换行
    logic [9:0]  div = 10'd0;
    logic [3:0]  bits = 4'd0, ch = 4'd0;
    logic [9:0]  frame = 10'h3ff;
    wire  [3:0]  nib   = 4'(ids >> (6'd36 - {ch, 2'b00}));
    wire  [7:0]  ascii = (ch == 4'd10) ? 8'h0a : (nib < 4'd10) ? 8'h30 + 8'(nib) : 8'h57 + 8'(nib);
    always_ff @(posedge CLK25) if (done && ch < 4'd11) begin
        div <= (div == 10'd650) ? 10'd0 : div + 10'd1;
        if (div == 10'd650) begin
            bits  <= (bits == 4'd10) ? 4'd0 : bits + 4'd1;
            frame <= (bits == 4'd0) ? {1'b1, ascii, 1'b0} : {1'b1, frame[9:1]};
            if (bits == 4'd10) ch <= ch + 4'd1;
        end
    end
    assign UART_TX = frame[0];

    assign {SD_CS_N, SD_SCK, SD_MOSI, AUDIO, VGA_HS, VGA_VS} = 6'b101011;
    assign {PS2_CLK, PS2_DAT, EXT0, EXT1, EXT2, EXT3, EXT4, EXT5} = 8'bzzzzzzzz;
endmodule
