# 在实验目录里直接交作业，结果会记到网页上（labs/common.mk 和 cpu/cpu.mk 都 include 这一份）：
#   make grade-maj3    检查练习 maj3        make grade    检查这个目录的全部练习
#   make reset-maj3    把骨架恢复成最初的样子，你写的那份另存为 .mine
.PHONY: grade
grade:
	@python3 -B $(ROOT)/tools/grade.py --dir "$(CURDIR)" || true
grade-%:
	@python3 -B $(ROOT)/tools/grade.py --dir "$(CURDIR)" $* || true
reset-%:
	@python3 -B $(ROOT)/tools/grade.py --dir "$(CURDIR)" --reset $*
