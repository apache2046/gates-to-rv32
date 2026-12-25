# 练习：给 GDB 加一条命令 stops，参数是一个 struct stop 的指针。
# 顺着 next 一站一站走到 0 为止，每站印一行“名字 分钟”，最后印一共几站：3 stops
# 参数叫 $arg0；变量用 $ 开头；循环是 while 条件 … end。检查：make grade-stops
define stops
  set $s = $arg0
  # TODO
end
