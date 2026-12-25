// 场景：接下来一段流量是什么样子。约束写在这一层，几十笔才求解一次。
class scene;
    rand int       len;                          // 这一段有几笔
    rand bit [4:0] max_gap;                      // 每笔之间最多空几个周期

    constraint c_len   { len inside {[10:60]}; }
    constraint c_rate  { max_gap dist {0 := 4, [1:3] := 1, [12:20] :/ 3}; }
    constraint c_short { max_gap >= 12 -> len <= 20; }       // 很慢的段落短一点，省仿真时间
endclass
