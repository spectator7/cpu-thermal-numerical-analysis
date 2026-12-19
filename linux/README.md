# 多核处理器的短时热响应与任务调度实验

直接打开[调度验证](调度验证.html)或[原始实验汇总](结果.html)。[实验说明](实验说明.md)给出模型推导和指标定义。复算只需 Python 3.9+ 标准库。进入本目录后运行以下命令，不连接服务器，不会启动负载。

```sh
python3 analysis.py
python3 sensitivity.py
python3 report.py
python3 study.py
python3 study_report.py
python3 verify.py
python3 verify_study.py
```

## 数据与设计

- main.csv 来自 Ryzen 9 5900X（Linux 6.8.0-149），24 个逻辑线程。缓存分组为 A（0–5、12–17）和 B（6–11、18–23），每组 6 个物理核心。probe.csv 为先前四段绑核核对记录，0 对应 Tccd1，6 对应 Tccd2。匹配并不代表已校准传感器绝对温度。
- run_amd.py 先观测 8 秒，随后三轮各七段。每段运行 8 秒，停 6 秒。A/B 是 CPU 0/6，AA/BB 是 0+1/6+7，AB 每轮更换物理核，M2/M4 每 2/4 秒将两进程迁移至另一组。起始组随轮次交替。
- scale_amd.py 校验物理核和 L3 分组。scale.csv 的模式码两位分别表示 A、B 的进程数，保留前导零。各段工作 6 秒，停 4 秒，轮次间轮换核心。8 和 12 核只做均分，因为任一组最多 6 个物理核。不同系列持续时间不同，只在同一系列同一并发度内比较策略。
- 每个进程重复 Python sum(range(50000))，nice 19。每满 100 次报告一次，结束行的 batches_x100_done 为所有进程完整百次批数总和。折算每秒次数按名义时长，包含启动和迁移开销，单进程尾部少记不足 100 次。相同并发不保证功耗相同。
- 每 0.5 秒先读取 k10temp，再决定下一间隔绑核，sec 用单调时钟。nA、nB 是下个间隔的进程数。统计使用启动后第 0.5 秒至停止时刻（含）。busy_pct 是全机上一间隔的忙碌率，首行占位；khz* 是少数逻辑核在调度切换附近的频率快照；fan1_rpm 未确认物理位置。Tctl 与 CCD 通道独立读取，未假定前者为两者最大值。间歇并不保证达到热平衡。
- Intel 的 passive_intel.csv 和 Mac 的 mac.csv 是前期独立采样，未追加负载。时间轴与 AMD 不同步。Intel 的 core_id 不连续，温度按物理核心编号，忙碌率按两个逻辑线程合并。Mac18,5 的 27 个 PMU tdie 条目含同名项，没有核温标定。

## 复采说明

原始采集脚本放在本目录供审阅。仅在 AMD 空闲时以普通用户用 SSH 标准输入逐个传入 run_amd.py、scale_amd.py，标准输出另存为新的 CSV，避免覆盖原数据。实际命令形式为 ssh <AMD别名> python3 -u - < run_amd.py > main_repeat.csv。两程序均拒绝非 5900X 或启动负载大于 1.5 的主机，工作进程自行限时 10 秒，监控任一温度达到 80℃ 或忙碌率、负载超过脚本门限即退出。门限是本实验的停止设置。不要并发运行。probe.py 是前测程序。Intel 仅用 nice -n 19 python3 passive_intel.py 读取现有系统统计。Mac 上先 clang sensors.c -framework IOKit -framework CoreFoundation -o sensors，再用 python3 collect_mac.py 采集。

## 模型与复算文件

model.py 实现线性常系数分段精确传播、最小二乘、Euler、改进 Euler、经典 RK4。每个模态用标量指数更新，显式算法采用相应的稳定多项式，线性常输入条件下与逐级计算等价。每个观测间隔内保持线程分配不变。拟合先粗网格搜索共同衰减率，再逐步缩小对数邻域，限制 0.1 ≤ a ≤ b ≤ 12（单位 1/s）。固定速率后，平衡项线性进入预测值，使用带主元消元解小规模正规方程。局部搜索不保证全局最优。实际观测不足以辨识物理热阻、热容和独立芯粒功耗。

- trials.csv 为逐段数据，groups.csv 为三轮均值和样本标准差。peak、avg、start 对应 Tctl 峰值、段平均、启动前读数，maxccd 是两芯粒的最高读数，gap 是平均绝对温差，rate 是每秒完成的求和次数。
- parameters.json 保存拟合值。单节点顺序为时间常数、基线、增量；双节点为 a、b、按 A0/A1/A2/B0/B1/B2 排列的驱动项。
- predictions.csv 含实测和逐点预测。errors.csv 的 test 是 AMD 留出轮，probe 是已有的异采样前测，仅作补充。sensitivity.csv 将训练数据抽稀后再用相同留出轮复核。
- convergence.csv 对照解析解验证收敛阶，integration.csv 比较留出轮的最大数值偏差。它们衡量积分误差，和传感器预测误差的含义不同。

## 中止记录与解释边界

多核首次连续计算（high_partial.py）在 6 核同组的第 2 秒触及停止条件。high_partial.csv 截至 39.5 秒，终止观测由异常输出记录在 guard.txt。此前完成的三个 4 核段也没有混入正式汇总。保留文件用于审计，不建议重跑中止版本。正式多核组 scale_amd.py 统一改为 20 毫秒周期内先计算约 8 毫秒再等待，目标占空比 40%，单次求和可能跨越 8 毫秒边界。采样周期恰为工作周期整数倍，存在相位偏差，峰值为已采到的峰值。实测忙碌率和工作量可在 trials.csv 查看。

paired.py 在生成页面时输出 contrasts.csv，记录同轮均分减去集中方案的 Tctl 峰值差。每行保留三次结果，样本量有限，不做显著性推断。运行 python3 verify.py 可在复算后核验记录、绑核与调度序列，并交叉检查分级公式和模态算法的结果。
