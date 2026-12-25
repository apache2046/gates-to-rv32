# 语言特性支持表：features/ 里每个文件只用一种特性、自己检查结果，拿去给每个工具各跑一遍。
#   make show                    不运行，把上次的结果排成表打印（也可以直接看 matrix.txt）
#   make one F="a_or r_dist"     只跑这几个特性，看每个工具怎么说
#   make matrix                  全部特性 × 全部工具，重写 matrix.json 和 matrix.txt（几分钟）
#   make recheck                 全部重跑一遍，和 matrix.json 比，换了工具版本之后用它看哪些格子变了
#   make sva-ref [EXPLAIN=1]     断言的期望值和一个独立的参考模型核对；EXPLAIN=1 打印每一次尝试的经过
#   make sva-fuzz                五十多种断言写法 × 3000 段随机波形，Verilator 和参考模型逐拍对账，写 sva_forms.txt
#   make check                   快的几项：参考模型、抽查 14 个特性、300 段随机波形
OWN_CHECK = 1
include ../common.mk
SAMPLE = d_enum_fsm d_struct_local d_case_inside t_queue t_four_state p_clocking p_program c_virtual r_dist r_solve_before v_cross a_or a_first_match s_dpi_import

.PHONY: show one matrix recheck sva-ref sva-fuzz
show:
	@$(PY) run_matrix.py --show

one: | $(B)
	$(PY) run_matrix.py $(F)

matrix: | $(B)
	$(PY) run_matrix.py

recheck: | $(B)
	$(PY) run_matrix.py --check

sva-ref:
	$(PY) sva_ref.py $(if $(EXPLAIN),--explain)

sva-fuzz: | $(B)
	$(PY) sva_fuzz.py

check: | $(B)
	@$(PY) sva_ref.py | tail -1
	@$(PY) run_matrix.py --check $(SAMPLE)
	@$(PY) sva_fuzz.py --trials 300 --check
	@echo "CHECK PASS：sv_features"
