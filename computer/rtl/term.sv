// 一台硬件终端：它听着处理器串口发出来的那根线，把听到的字显示在屏幕上。
// 它是另一台机器，只是碰巧和处理器住在同一颗芯片里：有自己的时钟（25 MHz，也就是像素时钟），自己的串口接收器。
// 处理器不知道它的存在，所以任何会用串口的程序，不改一个字，就有了屏幕。
//
//   line ──► uart16_rx ──► term_ctl ──► 字符内存 ──► vga_text ──► 显示器
//                                         ▲
//   处理器也可以绕过串口，直接改字符内存：游戏要的是快
//
// 直接访问（APB，在处理器的时钟里）：第 i 格在偏移 4 × i 处，i = 0 – 1999，一个字管一格
//   第 7 – 0 位  字符（0 – 31 号是图形，见 font.txt）     第 11 – 8 位  字色      第 15 – 12 位  底色
// 先让终端复原（发 ESC c），画面就从第 0 格开始：第 r 行第 c 列是第 80 × r + c 格，直到有人让画面滚动为止。
module term #(
    parameter int DIV  = 40,                 // 串口：时钟 ÷ (16 × 波特率)。25 MHz ÷ (16 × 40) = 39 062，和 38 400 差 1.7%
    parameter     FONT = ""
) (
    input  logic        clk,                 // 25 MHz
    input  logic        rst,
    input  logic        line,                // 接处理器的 tx
    output logic        tick,                // 每 1/16 位一次，键盘那一边也用它
    // 有人问光标在哪里，见 term_ctl.sv
    output logic        ask,
    output logic [7:0]  row,
    output logic [7:0]  col,
    // 显示器
    output logic        hs,
    output logic        vs,
    output logic [1:0]  r,
    output logic [1:0]  g,
    output logic [1:0]  b,
    // APB
    input  logic        pclk,
    input  logic        prst,
    input  logic        psel,
    input  logic        penable,
    input  logic        pwrite,
    input  logic [31:0] paddr,
    input  logic [31:0] pwdata,
    input  logic [3:0]  pstrb,
    output logic [31:0] prdata,
    output logic        pready,
    output logic        pslverr
);
    // ── 串口接收 ──
    logic [$clog2(DIV)-1:0] cnt;
    logic                   got, frame_err, brk;
    logic [7:0]             ch;
    assign tick = (cnt == '0);
    always_ff @(posedge clk) cnt <= rst ? '0 : tick ? ($clog2(DIV))'(DIV - 1) : cnt - 1'b1;
    uart16_rx u_rx (.clk, .rst, .tick, .rx(line), .got, .data(ch), .frame_err, .brk);

    // ── 大脑 ──
    logic        ctl_we, cursor_on;
    logic [15:0] ctl_data;
    logic [10:0] top, cursor;
    term_ctl u_ctl (
        .clk, .rst, .got(got && !frame_err), .ch, .we(ctl_we), .wdata(ctl_data), .top, .cursor, .cursor_on, .ask, .row, .col
    );

    // ── 处理器来访 ── 两边的时钟不同，靠两根“翻转一下就算一次”的线传话：
    //   req 翻转 = 来了一次访问，地址和数据这时已经摆好，而且会一直摆到对方答话；ack 跟着翻成一样 = 做完了
    logic       req, ack, open;
    logic [1:0] ack_s, req_s;
    always_ff @(posedge pclk) begin
        ack_s <= {ack_s[0], ack};
        if (prst) begin
            req   <= 1'b0;
            ack_s <= 2'b00;
        end else if (psel && !penable)       // SETUP 周期：这次传输刚开始
            req <= !req;
    end
    assign pready  = (ack_s[1] == req);
    assign pslverr = 1'b0;

    logic        host_we, host_got;
    logic [2:0]  phase;
    logic [15:0] host_data, cell_;                                           // cell_：字符内存上个周期读出来的那一格
    assign open    = (req_s[1] != ack);
    assign host_we = open && pwrite && !ctl_we;                              // 大脑要写的时候让它先写
    always_ff @(posedge clk) begin
        req_s    <= {req_s[0], req};
        host_got <= open && !pwrite && phase == 3'd4;                        // 这个周期借了读口，下个周期数据就在 cell_ 上
        if (host_got) host_data <= cell_;
        if (host_we || host_got) ack <= req_s[1];
        if (rst) begin
            req_s    <= 2'b00;
            ack      <= 1'b0;
            host_got <= 1'b0;
        end
    end
    assign prdata = {16'd0, host_data};

    // ── 字符内存和字库 ──
    logic [10:0] scan_addr, font_addr;
    logic [7:0]  font_bits;
    mem_1r1w #(.DEPTH(2048), .WIDTH(16)) u_text (
        .clk, .we(ctl_we || host_we), .waddr(ctl_we ? cursor : paddr[12:2]), .wdata(ctl_we ? ctl_data : pwdata[15:0]),
        .raddr((phase == 3'd4) ? paddr[12:2] : scan_addr), .rdata(cell_)
    );
    rom8 #(.DEPTH(2048), .INIT(FONT)) u_font (.clk, .addr(font_addr), .data(font_bits));

    vga_text u_vga (
        .clk, .rst, .phase, .addr(scan_addr), .cell_, .font_addr, .font_bits, .top, .cursor, .cursor_on, .hs, .vs, .r, .g, .b
    );

    logic unused;
    assign unused = &{1'b0, brk, paddr[31:13], paddr[1:0], pwdata[31:16], pstrb};
endmodule
