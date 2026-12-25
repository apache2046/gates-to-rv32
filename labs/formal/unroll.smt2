; 手工展开一个两位计数器：en 为 1 就加一，数到 2 回到 0。问：3 个周期之内到得了 3 吗？
(define-fun next ((s (_ BitVec 2)) (en Bool)) (_ BitVec 2)
  (ite en (ite (= s #b10) #b00 (bvadd s #b01)) s))

(declare-const s0 (_ BitVec 2)) (declare-const s1 (_ BitVec 2))
(declare-const s2 (_ BitVec 2)) (declare-const s3 (_ BitVec 2))
(declare-const en0 Bool) (declare-const en1 Bool) (declare-const en2 Bool)

(assert (= s0 #b00))                      ; 第 0 步：复位之后的状态
(assert (= s1 (next s0 en0)))             ; 每一个周期抄一份电路
(assert (= s2 (next s1 en1)))
(assert (= s3 (next s2 en2)))

(push)
(assert (or (= s1 #b11) (= s2 #b11) (= s3 #b11)))
(echo "到得了 3 吗？")
(check-sat)
(pop)

(assert (or (= s1 #b10) (= s2 #b10) (= s3 #b10)))
(echo "到得了 2 吗？")
(check-sat)
(get-value (s0 en0 s1 en1 s2 en2 s3))
