// 三个模块，单看哪一个都没有问题：前台有人来就叫号；窗口被叫到、又正忙，就请前台等一等
module front (
    input  logic req,
    input  logic hold,
    output logic call
);
    assign call = req & ~hold;
endmodule

module window (
    input  logic call,
    input  logic busy,
    output logic hold
);
    assign hold = call & busy;
endmodule

module desk (
    input  logic req,
    input  logic busy,
    output logic call
);
    logic hold;
    front  u_front  (.req(req), .hold(hold), .call(call));
    window u_window (.call(call), .busy(busy), .hold(hold));
endmodule
