module t;
    task wait_two(input int a, b);
        fork
            #(a);
            #(b);
        join_any
        disable fork;
    endtask
    initial begin
        wait_two(10, 30);
        if ($time == 10) $display("PASS");
    end
endmodule
