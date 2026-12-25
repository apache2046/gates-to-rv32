// @title illegal_bins：碰到就报错
// @expect 先走合法的一次\s*再走不合法的一次[\s\S]*(?i:illegal)
module tb;
    logic [1:0] x;
    covergroup cg;
        coverpoint x {
            bins         ok [] = {[0:2]};
            illegal_bins never = {3};
        }
    endgroup
    cg c = new;
    initial begin
        $display("先走合法的一次");
        x = 1; c.sample();
        $display("再走不合法的一次");
        x = 3; c.sample();
        #1 $finish;
    end
endmodule
