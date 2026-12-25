// JTAG 的 TAP 控制器：只看 tms 一根线，就知道现在该装、该移、还是该收。整个模块只有 tck 这一个时钟。
//   tms、tdi 在 tck 的上升沿采样；tdo 在下降沿才变，对面在下一个上升沿来看它时，已经稳了半个周期。
//   指令寄存器 ir 决定接下来扫描的是哪一个数据寄存器；数据寄存器自己在外面（jtag_dtm.sv）。
// 没有复位线：不管现在在哪个状态，tms = 1 连走 5 个上升沿，一定回到 TEST_LOGIC_RESET。调试器总是先这样做。
module jtag_tap (
    input  logic       tck,
    input  logic       tms,
    input  logic       tdi,
    output logic       tdo,
    // 给数据寄存器
    output logic [4:0] ir,                  // 选中了哪一个数据寄存器
    output logic       reset,               // 在 TEST_LOGIC_RESET 里
    output logic       capture,             // 下一个上升沿：把要送出去的值装进移位寄存器
    output logic       shift,               // 下一个上升沿：移一位
    output logic       update,              // 下一个上升沿：这一趟扫描结束，收下移进来的值
    input  logic       dr_out               // 移位寄存器的最低位：最先送出去的就是它
);
    // 16 个状态正好用满 4 位，没有“不该出现的状态”
    typedef enum logic [3:0] {
        TEST_LOGIC_RESET, RUN_TEST_IDLE,
        SELECT_DR, CAPTURE_DR, SHIFT_DR, EXIT1_DR, PAUSE_DR, EXIT2_DR, UPDATE_DR,
        SELECT_IR, CAPTURE_IR, SHIFT_IR, EXIT1_IR, PAUSE_IR, EXIT2_IR, UPDATE_IR
    } state_t;
    logic [3:0] state;

    always_ff @(posedge tck) begin
        case (state)                    //      tms = 1            tms = 0
            TEST_LOGIC_RESET: state <= tms ? TEST_LOGIC_RESET : RUN_TEST_IDLE;
            RUN_TEST_IDLE:    state <= tms ? SELECT_DR        : RUN_TEST_IDLE;
            // 数据寄存器这一列
            SELECT_DR:        state <= tms ? SELECT_IR        : CAPTURE_DR;
            CAPTURE_DR:       state <= tms ? EXIT1_DR         : SHIFT_DR;
            SHIFT_DR:         state <= tms ? EXIT1_DR         : SHIFT_DR;
            EXIT1_DR:         state <= tms ? UPDATE_DR        : PAUSE_DR;
            PAUSE_DR:         state <= tms ? EXIT2_DR         : PAUSE_DR;
            EXIT2_DR:         state <= tms ? UPDATE_DR        : SHIFT_DR;
            UPDATE_DR:        state <= tms ? SELECT_DR        : RUN_TEST_IDLE;
            // 指令寄存器这一列，形状一模一样
            SELECT_IR:        state <= tms ? TEST_LOGIC_RESET : CAPTURE_IR;
            CAPTURE_IR:       state <= tms ? EXIT1_IR         : SHIFT_IR;
            SHIFT_IR:         state <= tms ? EXIT1_IR         : SHIFT_IR;
            EXIT1_IR:         state <= tms ? UPDATE_IR        : PAUSE_IR;
            PAUSE_IR:         state <= tms ? EXIT2_IR         : PAUSE_IR;
            EXIT2_IR:         state <= tms ? UPDATE_IR        : SHIFT_IR;
            UPDATE_IR:        state <= tms ? SELECT_DR        : RUN_TEST_IDLE;
            default:          state <= TEST_LOGIC_RESET;
        endcase
    end

    assign reset   = state == TEST_LOGIC_RESET;
    assign capture = state == CAPTURE_DR;
    assign shift   = state == SHIFT_DR;
    assign update  = state == UPDATE_DR;

    // ── 指令寄存器 ──
    logic [4:0] ir_shift;
    always_ff @(posedge tck) begin
        if (state == CAPTURE_IR)    ir_shift <= 5'b00001;               // 标准规定最低两位是 01：调试器靠它数链上有几位
        else if (state == SHIFT_IR) ir_shift <= {tdi, ir_shift[4:1]};
        if (reset)                   ir <= 5'h01;                       // 复位后选中 IDCODE，一上来就能问“你是谁”
        else if (state == UPDATE_IR) ir <= ir_shift;
    end

    // ── tdo ──  移动的时候才有意义
    always_ff @(negedge tck)
        tdo <= (state == SHIFT_IR) ? ir_shift[0] : dr_out;
endmodule
