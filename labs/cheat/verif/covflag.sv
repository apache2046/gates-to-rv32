// 编译时加不加 --coverage-user，差在哪里：一个覆盖组，一条 cover property，各报告自己数到了什么
module covflag;
    logic clk = 1'b0;
    int   x = 0, hits = 0;
    always #5 clk = ~clk;
    always @(posedge clk) x <= x + 1;

    covergroup cg @(posedge clk);
        coverpoint x { bins low = {[0:3]}; bins high = {[4:7]}; }
    endgroup
    cg c = new;

    cover property (@(posedge clk) x == 5) hits++;      // x 等于 5 的那个周期，加一

    initial begin
        repeat (10) @(posedge clk);
        #1 $display("覆盖组 %0.0f%%，cover property 数到 %0d 次", c.get_inst_coverage(), hits);
        $finish;
    end
endmodule
