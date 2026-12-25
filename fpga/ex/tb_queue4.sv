module tb_queue4;
    logic        clk = 1'b0, rst = 1'b1, push = 1'b0;
    logic [71:0] din = 72'd0, head, second;
    logic [1:0]  pop = 2'd0;
    logic [2:0]  count;
    logic [71:0] model [$];
    int          n;
    queue4 dut (.*);
    always #5 clk = ~clk;
    initial begin
        for (int i = 0; i < 20000; i++) begin
            @(negedge clk);
            if (rst) model.delete();
            else begin
                for (int k = 0; k < int'(pop); k++) void'(model.pop_front());
                if (push) model.push_back(din);
            end
            #1;
            if (i > 1 && (count !== 3'(model.size()) || (model.size() > 0 && head !== model[0]) || (model.size() > 1 && second !== model[1]))) begin
                $display("FAIL  第 %0d 个周期：应当有 %0d 个，count = %0d，队头 %h", i, model.size(), count, head);
                $fatal(1);
            end
            rst  = (i < 2) || ($urandom_range(500) == 0);
            n    = model.size();
            push = (n < 4) && ($urandom_range(3) != 0);
            pop  = 2'($urandom_range(n > 2 ? 2 : n));
            din  = {$urandom, $urandom, 8'($urandom)};
        end
        $display("功能正确：两万个周期，和参考队列处处相同");
        $finish;
    end
endmodule
