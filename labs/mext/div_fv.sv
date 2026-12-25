// 除法器的形式验证。被测的是《状态机加数据通路》一章里的 divseq，N 位除 N 位，操作数由求解器任意选。
//   HOW = 1  直接问：算完时 a 是不是等于 q × b + r。求解器要对付一个 N × N 位的乘法
//   HOW = 0  换个说法：每走一步，“处理过的那几位 = 商 × 除数 + 余数”都成立。乘积跟着商一步步攒出来：
//            商左移一位、补上一位，乘积就左移一位、加上 b 或者 0。全程只有加法和移位，没有乘法
module div_fv #(
    parameter int N   = 8,
    parameter bit HOW = 1'b0
) (
    input logic         clk,
    input logic         rst,
    input logic         start,
    input logic [N-1:0] a,
    input logic [N-1:0] b
);
    logic         busy, done;
    logic [N-1:0] q, r;
    divseq #(.N(N)) dut (.clk, .rst, .start, .a, .b, .busy, .done, .q, .r);

    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always @(posedge clk) if (!started) assume (rst);

    // 开始的时候记下操作数；除以 0 另外有规定，这里不管
    logic [N-1:0] a0, b0;
    logic         have = 1'b0;
    always_ff @(posedge clk) begin
        if (rst) have <= 1'b0;
        else if (start && !busy) begin
            have <= 1'b1;
            a0   <= a;
            b0   <= b;
        end
    end
    always @(posedge clk) assume (b != '0);

    generate
        if (HOW) begin : g_direct
            always @(posedge clk) if (!rst && done) begin
                a_value:     assert ({{N{1'b0}}, a0} == {{N{1'b0}}, q} * {{N{1'b0}}, b0} + {{N{1'b0}}, r});
                a_remainder: assert (r < b0);
            end
        end else begin : g_step
            logic [N-1:0]       head;               // 被除数里处理过的那几位
            logic [N-1:0]       quot;               // 到目前为止的商
            logic [N-1:0]       prod;               // quot × b0
            logic [$clog2(N):0] steps;              // 处理了几位
            always_ff @(posedge clk) begin
                if (start && !busy) begin
                    head  <= '0;
                    quot  <= '0;
                    prod  <= '0;
                    steps <= '0;
                end else if (busy) begin
                    head  <= {head[N-2:0], dut.quo[N-1]};
                    quot  <= {quot[N-2:0], dut.fits};
                    prod  <= {prod[N-2:0], 1'b0} + (dut.fits ? b0 : '0);
                    steps <= steps + 1'b1;
                end
            end

            // 任意挑一位来盯：没有初值、也从不改变的寄存器，值由求解器随便选。对它成立，就对每一位都成立
            logic [$clog2(N)-1:0] i;
            logic [$clog2(N):0]   at, ago;
            always_ff @(posedge clk) i <= i;
            assign at  = steps + {1'b0, i};          // 被除数的第 i 位现在走到了哪里
            assign ago = steps - {1'b0, i} - 1'b1;   // 第 i 步得到的那位商现在走到了哪里
            always @(posedge clk) if (!rst && have && started) begin
                a_sum:   assert (prod <= head && head - prod == dut.rem);          // 处理过的 = 商 × 除数 + 余数
                a_less:  assert (dut.rem < b0 && dut.dvsr == b0);                  // 余数总比除数小
                a_head:  assert ((head & ({N{1'b1}} << steps)) == '0);             // 处理了几位，head 就只有几位
                a_dvd:   assert (at < N ? dut.quo[at[$clog2(N)-1:0]] == a0[i]      // 没处理的位原样待着，
                                        : head[at - N] == a0[i]);                  //   处理过的都进了 head
                a_quot:  assert (i >= steps || dut.quo[ago[$clog2(N)-1:0]] == quot[ago[$clog2(N)-1:0]]);      // 输出的商就是 quot
                a_steps: assert (busy ? steps < N && steps == {1'b0, dut.cnt} : steps == N);
            end
        end
    endgenerate
endmodule
