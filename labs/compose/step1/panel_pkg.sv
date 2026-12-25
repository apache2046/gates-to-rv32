// 灯控器的公共约定。第一步：先把散在代码里的数字都换成名字
package panel_pkg;
    // 命令的最高两位是做什么，接着两位是哪一个设定
    typedef enum logic [1:0] {OP_READ, OP_WRITE, OP_WAIT, OP_NONE}     op_t;
    typedef enum logic [1:0] {FLD_MODE, FLD_LEVEL, FLD_RATE, FLD_NONE} field_t;

    typedef enum logic [1:0] {LAMP_OFF, LAMP_ON, LAMP_DIM, LAMP_BLINK} mode_t;      // 灯的四种模式

    localparam logic [7:0] ACK = 8'h06;             // ASCII 里“收到”和“没看懂”的编号
    localparam logic [7:0] NAK = 8'h15;
endpackage
