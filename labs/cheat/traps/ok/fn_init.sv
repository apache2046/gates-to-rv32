module t;
    function automatic int twice(input int a);
        int r;
        r = a + a;
        twice = r;
    endfunction
    initial if (twice(3) == 6) $display("PASS");
endmodule
