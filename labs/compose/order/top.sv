module top;
    int depth, lines;
    queue  u_queue  (.depth);
    logger u_logger (.lines);
    initial begin
        #1 $display("队列深度 = %0d", depth);
        $finish;
    end
endmodule
