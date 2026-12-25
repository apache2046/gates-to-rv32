// class 通过 virtual interface 碰到信号。三种驱动办法，三个一样的触发器各收到什么？
`timescale 1ns/1ps
interface ff_if (input logic clk);
    logic [7:0] d, q;
    clocking cb @(posedge clk);
        default input #1step output #1;
        output d;
        input  q;
    endclocking
endinterface

module ff (input logic clk, input logic [7:0] d, output logic [7:0] q);
    always_ff @(posedge clk) q <= d;
endmodule

module tb;
    class driver;
        virtual ff_if vif;                               // 指着一个 interface 实例的 handle
        string        how;
        function new(virtual ff_if vif, string how);
            this.vif = vif;
            this.how = how;
        endfunction
        task send(input logic [7:0] x);                  // 等到时钟沿，把 x 送出去
            case (how)
                "=":       begin @(posedge vif.clk); vif.d = x;     end
                "<=":      begin @(posedge vif.clk); vif.d <= x;    end
                default:   begin @(vif.cb);          vif.cb.d <= x; end
            endcase
        endtask
    endclass

    logic clk = 1'b0;
    always #5 clk = ~clk;                                // 上升沿在 5、15、25 …
    ff_if b1 (.clk(clk)), b2 (.clk(clk)), b3 (.clk(clk));
    ff    u1 (.clk(clk), .d(b1.d), .q(b1.q));
    ff    u2 (.clk(clk), .d(b2.d), .q(b2.q));
    ff    u3 (.clk(clk), .d(b3.d), .q(b3.q));

    driver d1, d2, d3;

    initial begin
        $dumpfile("build/clocking.vcd");
        $dumpvars(0, tb);
        b1.d = 8'h00; b2.d = 8'h00; b3.d = 8'h00;
        d1 = new(b1, "="); d2 = new(b2, "<="); d3 = new(b3, "clocking");
        #20;
        fork d1.send(8'hA1); d2.send(8'hA1); d3.send(8'hA1); join        // 都在 25 ns 的沿上送
        #2 $display("25 ns 的沿过后：q = %h（=）  %h（<=）  %h（clocking）", b1.q, b2.q, b3.q);
        #10 $display("35 ns 的沿过后：q = %h（=）  %h（<=）  %h（clocking）", b1.q, b2.q, b3.q);
        if (b2.q != 8'hA1 || b3.q != 8'hA1) $fatal(1, "FAIL  clocking");
        #10 $display("PASS  clocking");
        $finish;
    end
endmodule
