// @title 类里通过虚接口用 clocking 块：vif.cb.信号
interface bus_if (input logic clk);
    logic [7:0] d, q;
    clocking cb @(posedge clk);
        default input #1step output #1;
        output d;
        input  q;
    endclocking
endinterface

module tb;
    `include "check.svh"
    logic clk = 0;
    always #5 clk = ~clk;
    bus_if b (.clk(clk));
    always @(posedge clk) b.q <= b.d;
    class agent;
        virtual bus_if vif;
        task run(output logic [7:0] r1, r2);
            @(vif.cb);                               // 5
            vif.cb.d <= 8'h21;                       // 6 时驱动出去
            @(vif.cb);                               // 15：触发器此刻才收下 21，采到的 q 还是旧的
            r1 = vif.cb.q;
            @(vif.cb);                               // 25：采到 21
            r2 = vif.cb.q;
        endtask
    endclass
    agent a;
    logic [7:0] r1, r2;
    initial begin
        b.d = 8'h00; b.q = 8'h00;
        a = new;
        a.vif = b;
        a.run(r1, r2);
        `CHECK(r1, 8'h00) `CHECK(r2, 8'h21) `CHECK($time, 64'd25)
        `DONE
    end
endmodule
