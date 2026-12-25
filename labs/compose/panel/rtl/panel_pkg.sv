// 灯控器的公共约定：命令、回音、一盏灯的设定各长什么样，还有几个常数。
// 设计里每个模块都从这里取，改一处，处处跟着改。
package panel_pkg;
    // ── 命令：电脑发来的两个字节。先写的字段在高位：第一个字节是 op、field、lamp，第二个字节是 data ──
    typedef enum logic [1:0] {OP_READ, OP_WRITE, OP_WAIT, OP_NONE}         op_t;
    typedef enum logic [1:0] {FLD_MODE, FLD_LEVEL, FLD_RATE, FLD_NONE}     field_t;

    typedef struct packed {
        op_t        op;
        field_t     field;          // 要读写哪一个设定
        logic [3:0] lamp;           // 几号灯
        logic [7:0] data;
    } cmd_t;

    // ── 回音：每条命令执行完，送回两个字节 ──
    typedef struct packed {
        logic [7:0] status;         // ACK 或者 NAK
        logic [7:0] data;           // 读命令读到的值，别的命令是 0
    } reply_t;

    localparam logic [7:0] ACK = 8'h06;             // ASCII 里“收到”和“没看懂”的编号
    localparam logic [7:0] NAK = 8'h15;

    // ── 一盏灯的设定 ──
    typedef enum logic [1:0] {LAMP_OFF, LAMP_ON, LAMP_DIM, LAMP_BLINK}     mode_t;

    typedef struct packed {
        mode_t      mode;
        logic [7:0] level;          // DIM：256 个周期里亮几个
        logic [7:0] rate;           // BLINK：每 rate + 1 个节拍翻一次
    } lamp_cfg_t;

    localparam int MAX_LAMP = 16;                   // 命令里的灯号只有 4 位

    // ── 展开时就算好的函数：由时钟频率和波特率算出分频，以及它的误差（千分之几）──
    function automatic int clks_per_bit(input int clk_hz, input int baud);
        clks_per_bit = (clk_hz + baud / 2) / baud;                          // 四舍五入
    endfunction

    function automatic int baud_err(input int clk_hz, input int baud);
        int real_hz;
        real_hz  = clks_per_bit(clk_hz, baud) * baud;                       // 这个分频恰好对应的时钟
        baud_err = (real_hz > clk_hz ? real_hz - clk_hz : clk_hz - real_hz) / (clk_hz / 1000);
    endfunction
endpackage
