// 工具：Yosys
// 现象：不认
// 说明：`import 包::*`，写在模块头上或者模块里
// 改法：每一处写全名 `包::名字`
package p; localparam int W = 8; endpackage
module t import p::*; (input logic [W-1:0] a, output logic [W-1:0] y);
    assign y = ~a;
endmodule
