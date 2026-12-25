// 测试台用：盯着一个 mbus 口，谁违反了规矩就说清楚是哪一条，然后停下。规矩本身写在 ../../rtl/mbus_rules.sv 里
`timescale 1ns/1ps
module mbus_watch #(
    parameter NAME = "mbus"
) (
    input logic           clk,
    input logic           rst,
    input mbus_pkg::req_t req,
    input mbus_pkg::rsp_t rsp
);
    logic [3:0] m_bad;
    logic [4:0] s_bad;
    mbus_rules u_rules (.clk, .rst, .req, .rsp, .m_bad, .s_bad);

    string text;
    always @(posedge clk) begin
        if (!rst && {m_bad, s_bad} !== 9'd0) begin
            text = "有信号是 x";
            if      (m_bad[0] === 1'b1) text = "主设备：请求还没被收下，a_valid 就撤了，或者内容变了";
            else if (m_bad[1] === 1'b1) text = "主设备：写数据还没被收下，w_valid 就撤了，或者内容变了";
            else if (m_bad[2] === 1'b1) text = "主设备：burst 的拍数不是 2 的幂，或者没有对齐";
            else if (m_bad[3] === 1'b1) text = "主设备：w_last 的位置不对";
            else if (s_bad[0] === 1'b1) text = "从设备：响应还没被取走，r_valid 就撤了，或者内容变了";
            else if (s_bad[1] === 1'b1) text = "从设备：响应来得太早";
            else if (s_bad[2] === 1'b1) text = "从设备：r_last 的位置不对";
            else if (s_bad[3] === 1'b1) text = "从设备：上一次访问还没完，又收了一个请求";
            else if (s_bad[4] === 1'b1) text = "从设备：收了不属于这次访问的写数据";
            $display("FAIL  %s 口，%0d ns，%s", NAME, $time, text);
            $fatal(1, "违反了 mbus 的规矩");
        end
    end
endmodule
