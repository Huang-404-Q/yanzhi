你是独立审查员 #4（干净上下文）。只读仓库 D:/workplace/金融助手插件，审查刚新增的“建议复盘 / 决策质量评估”功能：record_decision、evaluate_decisions、decisions.py、沪深300基准、decision-review skill 与 /decisions 命令。
重点维度：汇总：样本门槛 20、方向正确率分母、alpha 均值、按动作分组、无法评估/不足数据是否被误算成 0。
必读：gateway/yanzhi_gateway/decisions.py、indices.py、server.py 的 record_decision/evaluate_decisions、gateway/tests/test_decisions.py、skills/decision-review/SKILL.md、commands/decisions.md、README.md 相关段落。
只报仍存在的、可复现的 P0/P1（真实 A 股范围；样本<20 的统计不显著是已披露，不算 P1）：写输入、期望、实际、代码位置。已知并已披露：不计算年化/夏普、持有窗口重叠可能有偏、只用价格结果、历史财报/新闻 point-in-time 未做、历史仅取最近 500 日。不要改代码、不要跑测试或联网。写入 reviews/feat-decision-r1-4.md，最多 6 行；无 P0/P1 写“无 P0/P1”并给 3 行核对项。
