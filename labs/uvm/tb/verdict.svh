// 放在顶层 module 里：$finish 之后，final 块会执行一次，在这里给出最后的结论。
// 为什么需要它：`uvm_error 只是记一笔，`uvm_fatal 也只是调用 $finish，程序的退出码都是 0，脚本会以为通过了。
final begin
    uvm_report_server s;
    int               bad;
    s   = uvm_report_server::get_server();
    bad = s.get_severity_count(UVM_ERROR) + s.get_severity_count(UVM_FATAL);
    if (bad != 0) $fatal(1, "FAIL  报告里有 %0d 条错误", bad);
    $display("PASS  没有错误报告");
end
