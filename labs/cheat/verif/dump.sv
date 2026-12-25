// 波形记多少：+scope= 选一种。跑 2000 个周期，看文件多大
`timescale 1ns/1ps
module dump;
    logic       clk = 1'b0, rst = 1'b1;
    logic       in_valid = 1'b0, in_ready, out_valid, out_ready = 1'b0;
    logic [7:0] in_data = 8'd0, out_data;
    fifo dut (.*);
    always #5 clk = ~clk;
    always @(posedge clk) begin
        in_valid  <= $urandom_range(1) == 1;
        out_ready <= $urandom_range(1) == 1;
        in_data   <= 8'($urandom);
    end

    string scope;
    initial begin
        if (!$value$plusargs("scope=%s", scope)) scope = "all";
        $dumpfile({"build/dump_", scope, ".vcd"});
        case (scope)
            "all": $dumpvars(0, dump);                  // 这一层，和下面的每一层
            "top": $dumpvars(1, dump);                  // 只有这一层
            "dut": $dumpvars(0, dump.dut);              // 只有被测电路里面
            "last": begin                               // 只记最后 1000 ns
                #19_000;
                $dumpvars(0, dump);
            end
            default: ;
        endcase
    end
    initial begin
        #20 rst = 1'b0;
        #19_980 $finish(0);
    end
endmodule
