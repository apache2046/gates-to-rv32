// @title 虚接口 virtual interface：类里的代码够得着电路的信号
interface bus_if (input logic clk);
    logic       valid;
    logic [7:0] data;
endinterface

module sink (input logic clk, valid, input logic [7:0] data, output int sum);
    initial sum = 0;
    always @(posedge clk) if (valid) sum <= sum + int'(data);
endmodule

module tb;
    `include "check.svh"
    class driver;
        virtual bus_if vif;
        function new(virtual bus_if vif);
            this.vif = vif;
        endfunction
        task send(logic [7:0] d);
            @(negedge vif.clk);
            vif.valid = 1;
            vif.data  = d;
            @(negedge vif.clk);
            vif.valid = 0;
        endtask
    endclass
    logic clk = 0;
    int   sum;
    always #5 clk = ~clk;
    bus_if b (.clk(clk));
    sink   u (.clk(clk), .valid(b.valid), .data(b.data), .sum(sum));
    driver d;
    initial begin
        b.valid = 0;
        d = new (b);
        d.send(8'd10);
        d.send(8'd20);
        `CHECK(sum, 30)
        `DONE
    end
endmodule
