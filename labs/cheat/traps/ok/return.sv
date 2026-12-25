module t (input logic [7:0] a, b, output logic [7:0] y);
    function automatic logic [7:0] max2(input logic [7:0] p, q);
        max2 = (p > q) ? p : q;
    endfunction
    assign y = max2(a, b);
endmodule
