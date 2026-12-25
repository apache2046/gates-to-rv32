// 练习 refactor 的参考答案：约定放进包里，一路是一个模块，要几路由参数决定
package guard_pkg;
    typedef enum logic [1:0] {REG_HIGH, REG_LOW, REG_NEED, REG_ACK} reg_t;
    typedef enum logic [1:0] {IDLE, COUNTING, RINGING, SILENCED}    state_t;

    typedef struct packed {
        logic [7:0] high;                   // 采样大于它，算一次超限
        logic [7:0] low;                    // 报警以后，采样小于它才解除
        logic [3:0] need;                   // 连续几次超限才报警
    } limit_t;

    localparam limit_t LIMIT_RESET = {8'hff, 8'h00, 4'd1};
endpackage

// 一路：自己存着自己的三个设定，自己决定报不报警
module guard_ch (
    input  logic            clk,
    input  logic            rst,
    input  logic            wr,             // 高一个周期：写这一路的寄存器 which
    input  guard_pkg::reg_t which,
    input  logic [7:0]      wdata,
    input  logic            smp_valid,      // 高一个周期：这一路来了一个采样
    input  logic [7:0]      smp_data,
    output logic [7:0]      peak,
    output logic            alarm,
    output logic            buzz
);
    guard_pkg::limit_t limit;
    guard_pkg::state_t state;
    logic [3:0]        count;               // 已经连续超限几次
    logic              over, trip;

    always_ff @(posedge clk) begin
        if (rst) begin
            limit <= guard_pkg::LIMIT_RESET;
        end else if (wr) begin
            case (which)
                guard_pkg::REG_HIGH: limit.high <= wdata;
                guard_pkg::REG_LOW:  limit.low  <= wdata;
                guard_pkg::REG_NEED: limit.need <= wdata[3:0];
                default: ;
            endcase
        end
    end

    assign over  = (smp_data > limit.high);
    assign trip  = over && (count + 4'd1 >= limit.need);
    assign alarm = (state == guard_pkg::RINGING) || (state == guard_pkg::SILENCED);
    assign buzz  = (state == guard_pkg::RINGING);

    always_ff @(posedge clk) begin
        if (rst) begin
            state <= guard_pkg::IDLE;
            count <= 4'd0;
            peak  <= 8'd0;
        end else begin
            if (smp_valid && alarm) begin
                if (smp_data > peak)      peak  <= smp_data;
                if (smp_data < limit.low) state <= guard_pkg::IDLE;
            end else if (smp_valid && trip) begin
                state <= guard_pkg::RINGING;
                count <= 4'd0;
                peak  <= smp_data;
            end else if (smp_valid && over) begin
                state <= guard_pkg::COUNTING;
                count <= count + 4'd1;
            end else if (smp_valid) begin
                state <= guard_pkg::IDLE;
                count <= 4'd0;
            end
            // 同一个周期里又该解除、又写了“知道了”，按“知道了”算：老版本就是这样，后写的赋值生效
            if (wr && which == guard_pkg::REG_ACK && buzz) state <= guard_pkg::SILENCED;
        end
    end
endmodule

module guard #(
    parameter int N_CH = 4                          // 几路，2 – 64
) (
    input  logic                    clk,
    input  logic                    rst,
    input  logic                    wr,
    input  logic [$clog2(N_CH)+1:0] addr,           // 高两位是哪个寄存器，其余是第几路
    input  logic [7:0]              wdata,
    input  logic                    smp_valid,
    input  logic [$clog2(N_CH)-1:0] smp_ch,
    input  logic [7:0]              smp_data,
    input  logic [$clog2(N_CH)-1:0] rd_ch,
    output logic [7:0]              peak,
    output logic [N_CH-1:0]         alarm,
    output logic                    buzz
);
    localparam int CH_W = $clog2(N_CH);

    if (N_CH < 2 || N_CH > 64) begin : g_check
        $error("guard: N_CH must be 2 to 64");
    end

    guard_pkg::reg_t      which;
    logic [CH_W-1:0]      wr_ch;
    logic [N_CH-1:0][7:0] peaks;
    logic [N_CH-1:0]      buzzes;

    assign which = guard_pkg::reg_t'(addr[CH_W +: 2]);
    assign wr_ch = addr[CH_W-1:0];
    assign peak  = peaks[rd_ch];
    assign buzz  = |buzzes;

    for (genvar i = 0; i < N_CH; i++) begin : g_ch
        guard_ch u_ch (
            .clk, .rst,
            .wr(wr && wr_ch == CH_W'(i)), .which, .wdata,
            .smp_valid(smp_valid && smp_ch == CH_W'(i)), .smp_data,
            .peak(peaks[i]), .alarm(alarm[i]), .buzz(buzzes[i])
        );
    end
endmodule
