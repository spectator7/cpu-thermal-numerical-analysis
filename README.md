# 多核处理器热响应与数值分析

用真实测温数据研究两个问题：相同并发下，分散任务是否能降低温度？增加并发后，吞吐量和短时温升怎样变化？

| 实验 | 观测设计 | 结果 |
|---|---|---|
| AMD Ryzen 9 5900X | 15 种调度配置，各重复 3 次 | 双线程均分的平均峰值比集中 A 低 1.21℃，比集中 B 高 5.88℃ |
| Intel i9-10980XE | 18 个物理核心被动采样 32 秒 | 最大同时核温差为 27℃ |
| Apple M6 | 6 档进程并发，各重复 3 次 | 间歇任务的 12 进程吞吐量约为单进程的 10.20 倍 |

以上为短时观测。不同平台传感器口径不同，未测实际功耗。Mac 采用 PMU 通道均值，不能解释为 CPU 结温。

## Tctl 升温模型：能连续运行多久

[方法、检验和结论](linux/tctl/README.md)

给定温度上限，预测各放法能连续运行多久、需要休息多久。升温和降温使用不同的时间常数。任务来回迁移的 50 段数据未参与拟合，预测 RMSE 为 0.69 ℃，按放法查平均温度为 4.88 ℃。

## 20 毫秒采样与随机区组复验

[补充实验结果](linux/supplement/补充实验.html) · [方法与数据字典](linux/supplement/README.md) · [逐段统计](linux/supplement/trials.csv)

独立采集 10 轮 × 8 种策略的双进程样本，覆盖五种迁移周期和三种固定分配。完整计数与截断计数使用同一批任务，比较时保留全部区组。原实验结论仍按原数据呈现。

## 双芯粒调度与数值验证

[离线结果页](linux/调度验证.html) · [模型推导、实验设计与数据字典](linux/实验说明.md)

在 15 段双进程实验中，耦合模型预测每段平均芯粒温差的平均绝对误差为 1.47 ℃，静态查表为 2.94 ℃。以训练最快吞吐量的 98% 为门槛，均分在三轮都满足门槛且实测温差最小。峰值排序仍不可靠。

在仓库根目录运行 `python reproduce.py`，即可重建全部离线结果并核验。仅覆盖派生结果，保留原始记录。核验使用 assert，请勿启用 Python 优化模式。

## 分步复算

使用 Python 3.9 或更新版本，无第三方依赖。以下步骤只读取仓库中的数据，不启动负载。生成的 HTML 图表可在浏览器中离线打开。

```sh
cd linux
python3 analysis.py
python3 sensitivity.py
python3 report.py
python3 study.py
python3 study_report.py
python3 verify.py
python3 verify_study.py
cd supplement
python3 evaluate.py
python3 rates.py
python3 adjust.py
python3 publish.py
python3 verify.py
cd ../tctl
python3 study.py
python3 figures.py
python3 verify.py
cd ../../mac
python3 analyze_mac.py
```

- [Linux 实验说明](linux/README.md) · [离线结果页](linux/结果.html)
- [Mac 实验说明](mac/README.md) · [离线结果页](mac/结果.html)

## 方法与验证

用分段常输入的一阶和双节点常微分方程建模，以最小二乘法估计参数。前两轮拟合，第三轮留出验证。对照分段解析解检验 Euler、改进 Euler 和 RK4 的收敛阶，并区分数值积分误差与实测预测误差。

公开数据保留相对时间。复采脚本依赖具体硬件，请先阅读各目录的说明。Linux 多核组首次连续负载触发温度停止条件，该段单独存档，正式多核组统一使用约 40% 占空比。
