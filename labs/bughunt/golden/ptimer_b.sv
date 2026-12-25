// ptimer（乙）：同一份规格书的另一种写法。端口和行为与甲相同，内部没有一处相同。这一份也是正确的。
// 三处主要的不同：预分频倒着数；PRESC、PERIOD、CMP 平时只有一份，运行中被改写时才把旧值留下来接着用；pwm 直接来自一个触发器。
module ptimer (
    input  logic        clk,
    input  logic        rst,
    input  logic        we,
    input  logic [2:0]  addr,
    input  logic [15:0] wdata,
    output logic [15:0] rdata,
    input  logic        cap,
    output logic        pwm,
    output logic        irq
);
    logic        run, single, irq_wrap, irq_got, irq_lost;
    logic        f_wrap, f_got, f_lost;
    logic [7:0]  r_presc,  o_presc,  u_presc;       // r_ 软件写的；o_ 留下的旧值；u_ 正在用的
    logic [15:0] r_period, o_period, u_period;
    logic [15:0] r_cmp,    o_cmp,    u_cmp;
    logic [2:0]  old;                               // 谁正在用旧值：[0] PRESC [1] PERIOD [2] CMP
    logic [7:0]  left;                              // 离下一个节拍还有几个周期
    logic [15:0] now, snap;                         // COUNT 和 CAPT
    logic        seen;

    // 译码：四个可写的寄存器各一根线，清标志另有三根
    logic [3:0] sel;
    logic [2:0] wipe;
    assign sel  = (we && !addr[2]) ? 4'b0001 << addr[1:0] : 4'b0000;
    assign wipe = (we && (addr == 3'd6)) ? wdata[2:0] : 3'b000;

    assign u_presc  = old[0] ? o_presc  : r_presc;
    assign u_period = old[1] ? o_period : r_period;
    assign u_cmp    = old[2] ? o_cmp    : r_cmp;

    logic beat, back, edge_up, fresh;
    assign beat    = run && (left == 8'd0);
    assign back    = beat && !(now < u_period);
    assign edge_up = cap && !seen;
    assign fresh   = back || !run;                  // 下一个周期直接用寄存器里的值

    // 下一个周期的样子：pwm 来自触发器，所以要提前一拍算好
    logic        next_run;
    logic [7:0]  next_presc;
    logic [15:0] next_now, next_cmp;
    assign next_run   = sel[0] ? wdata[0] : (run && !(back && single));
    assign next_now   = back ? 16'd0 : now + {15'd0, beat};
    assign next_presc = !fresh ? u_presc : sel[1] ? wdata[7:0] : r_presc;
    assign next_cmp   = !fresh ? u_cmp   : sel[3] ? wdata      : r_cmp;

    always_ff @(posedge clk) begin
        if (rst) begin
            run    <= 1'b0;
            single <= 1'b0;
            {irq_lost, irq_got, irq_wrap} <= 3'd0;
            now    <= 16'd0;
            left   <= 8'd0;
            pwm    <= 1'b0;
        end else begin
            run <= next_run;
            now <= next_now;
            pwm <= next_run && (next_now < next_cmp);
            if (sel[0]) begin
                single <= wdata[1];
                {irq_lost, irq_got, irq_wrap} <= wdata[6:4];
            end
            if (beat || !run) left <= next_presc;
            else              left <= left - 8'd1;
        end
    end

    // 三个可以在运行中改写的寄存器
    always_ff @(posedge clk) begin
        if (rst) begin
            r_presc  <= 8'd0;
            r_period <= 16'hFFFF;
            r_cmp    <= 16'd0;
            o_presc  <= 8'd0;
            o_period <= 16'd0;
            o_cmp    <= 16'd0;
            old      <= 3'd0;
        end else begin
            if (sel[1]) begin
                r_presc <= wdata[7:0];
                if (!old[0]) o_presc <= r_presc;
            end
            if (sel[2]) begin
                r_period <= wdata;
                if (!old[1]) o_period <= r_period;
            end
            if (sel[3]) begin
                r_cmp <= wdata;
                if (!old[2]) o_cmp <= r_cmp;
            end
            old <= fresh ? 3'd0 : (old | sel[3:1]);
        end
    end

    // 捕获和三个标志
    logic freed;                                    // GOT 空着，或者软件这一拍正在清它
    assign freed = !f_got || wipe[1];
    always_ff @(posedge clk) begin
        if (rst) begin
            seen   <= 1'b0;
            snap   <= 16'd0;
            f_wrap <= 1'b0;
            f_got  <= 1'b0;
            f_lost <= 1'b0;
        end else begin
            seen <= cap;
            if (edge_up && freed)  snap   <= now;
            if (back)              f_wrap <= 1'b1;
            else if (wipe[0])      f_wrap <= 1'b0;
            if (edge_up)           f_got  <= 1'b1;
            else if (wipe[1])      f_got  <= 1'b0;
            if (edge_up && !freed) f_lost <= 1'b1;
            else if (wipe[2])      f_lost <= 1'b0;
        end
    end

    assign irq = (f_wrap && irq_wrap) || (f_got && irq_got) || (f_lost && irq_lost);

    assign rdata = ({16{addr == 3'd0}} & {9'd0, irq_lost, irq_got, irq_wrap, 2'd0, single, run})
                 | ({16{addr == 3'd1}} & {8'd0, r_presc})
                 | ({16{addr == 3'd2}} & r_period)
                 | ({16{addr == 3'd3}} & r_cmp)
                 | ({16{addr == 3'd4}} & now)
                 | ({16{addr == 3'd5}} & snap)
                 | ({16{addr == 3'd6}} & {13'd0, f_lost, f_got, f_wrap});
endmodule
