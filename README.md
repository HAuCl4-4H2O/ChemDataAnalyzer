# ChemDataAnalyzer

一个面向化学实验重复测量与校准曲线分析的本地命令行工具。

## 项目背景

重复测量统计、标准曲线拟合和未知样品浓度计算通常需要在电子表格中反复复制数据和填写公式。本项目希望将这一过程整理为可重复运行、结果可核对的流程，同时保留原始数据，不自动删除测量记录。

## 当前状态

项目处于初始开发阶段，核心计算功能尚未实现。第一阶段计划完成：

- 读取并检查 CSV 输入数据。
- 按样品分组，计算测量次数、平均值、样本标准差和相对标准偏差。
- 使用普通最小二乘法拟合标准曲线。
- 根据未知样品的平均响应计算浓度，并标记超出校准范围的结果。
- 导出统计表、校准结果、样品结果和校准曲线图。

## 规划的输入格式

每行代表一次测量，CSV 文件包含以下字段：

| 字段 | 含义 |
| --- | --- |
| `sample_id` | 样品或标准溶液编号 |
| `sample_type` | `standard` 表示标准溶液，`unknown` 表示未知样品 |
| `concentration` | 标准溶液的已知浓度；未知样品留空 |
| `response` | 本次测量得到的响应值 |

同一文件应采用统一的浓度和响应单位。程序只读取原始文件，不覆盖原始数据。

[examples/basic.csv](examples/basic.csv) 是用于核对计算过程的简单示例，不对应具体试剂或仪器。

## 规划的输出

- `summary.csv`：各样品的重复测量统计结果。
- `calibration.csv`：校准曲线的斜率、截距、决定系数和标准点数量。
- `results.csv`：未知样品的计算浓度及必要的警告。
- `calibration.png`：标准点和拟合曲线图。

## 开发环境

- Python 3.9.10
- Windows
- 初始阶段不依赖第三方 Python 包

在 Windows Git Bash 中建立开发环境：

```bash
git clone https://github.com/HAuCl4-4H2O/ChemDataAnalyzer.git
cd ChemDataAnalyzer
py -m venv .venv
source .venv/Scripts/activate
```

## AI 使用声明

项目在需求梳理、开发环境配置和初始文档整理过程中使用了 QoderCN。后续将补充核心代码的审查、测试、本人验证和代表性协作记录。
