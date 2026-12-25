// 灯控器的公共约定。第二步：总是一起出现的信号，捆成结构体
package panel_pkg;
    // ── 命令：两个字节。先写的字段在高位，所以第一个字节是 op、field、lamp，第二个是 data ──
    typedef enum logic [1:0] {OP_READ, OP_WRITE, OP_WAIT, OP_NONE}     op_t;
    typedef enum logic [1:0] {FLD_MODE, FLD_LEVEL, FLD_RATE, FLD_NONE} field_t;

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
    typedef enum logic [1:0] {LAMP_OFF, LAMP_ON, LAMP_DIM, LAMP_BLINK} mode_t;

    typedef struct packed {
        mode_t      mode;
        logic [7:0] level;          // DIM：256 个周期里亮几个
        logic [7:0] rate;           // BLINK：每 rate + 1 个节拍翻一次
    } lamp_cfg_t;
endpackage
