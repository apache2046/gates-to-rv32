; 鸡兔同笼：35 个头，94 只脚，各有几只？
(declare-const ji Int)
(declare-const tu Int)
(assert (>= ji 0))
(assert (>= tu 0))
(assert (= (+ ji tu) 35))
(assert (= (+ (* 2 ji) (* 4 tu)) 94))
(check-sat)
(get-value (ji tu))
