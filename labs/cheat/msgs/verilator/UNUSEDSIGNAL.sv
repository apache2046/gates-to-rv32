// 找：%Warning-UNUSEDSIGNAL
// 意思：声明了却没人用，或者有几位没人用
// 办法：删掉。故意留着的，名字里带 `unused` 就不再提醒
module t (input logic [7:0] a, output logic y);
    logic [3:0] n;
    assign n = a[3:0];
    assign y = a[7];
endmodule
