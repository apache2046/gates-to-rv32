// TAP 的证明。上电时在哪个状态、在做什么都不知道：求解器从 16 个状态里任意挑一个开始，tms、tdi 也由它挑。
module tap_fv (
    input logic tck,
    input logic tms,
    input logic tdi,
    input logic dr_out
);
    logic       tdo, reset, capture, shift, update;
    logic [4:0] ir;
    jtag_tap dut (.*);

    logic [2:0] ones   = 3'd0;              // tms 连着几个 1 了，数到 5 为止
    logic [2:0] steps  = 3'd0;              // 走了几步，数到 7 为止
    logic       known  = 1'b0;              // 到过 Test-Logic-Reset
    logic       loaded = 1'b0;              // 这一趟扫描已经装过值
    logic       was_reset = 1'b0;
    always_ff @(posedge tck) begin
        ones      <= !tms ? 3'd0 : ones == 3'd5 ? 3'd5 : ones + 3'd1;
        steps     <= steps == 3'd7 ? 3'd7 : steps + 3'd1;
        known     <= known || reset;
        loaded    <= capture || (loaded && !update && !reset);
        was_reset <= reset;

        a_five:   assert (ones != 3'd5 || reset);                       // 不管从哪里出发，连走 5 个 1 一定回到 Test-Logic-Reset
        a_idcode: assert (!was_reset || ir == 5'h01);                   // 从那里出来，选中的是 IDCODE
        a_one:    assert ({1'b0, reset} + {1'b0, capture} + {1'b0, shift} + {1'b0, update} <= 2'd1);     // 不会同时要做两样
        a_loaded: assert (!known || !(shift || update) || loaded);      // 移动、收下之前，一定先装过值

        c_four:   cover (steps == 3'd4 && ones == 3'd4 && !reset);      // 4 个 1 够不够？让它找一个不够的例子
    end
endmodule
