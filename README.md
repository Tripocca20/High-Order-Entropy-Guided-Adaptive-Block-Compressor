# LOC-COMP — 高阶熵引导的自适应分块压缩器

> 信息论课程大作业：基于一阶/二阶熵决策的自适应无损压缩器

## 项目简介

LOC-COMP 逐块分析数据的一阶熵（H1）和二阶条件熵（H2），根据局部特征动态选择最优压缩策略。分块边界由**熵变化**自动确定，而非固定尺寸。

### 核心策略

| 策略 | 代号 | 触发条件 | 说明 |
|:-----|:---:|:---------|:-----|
| RLE | 0 | H1 < 1.5 或 H2 < 0.1 | 极度重复或长游程数据，游程编码 |
| DPCM + Huffman | 1 | H1 > 6.5 且 H2/H1 < 0.6 | 高熵+强数值连续（如正弦波信号），差分将高熵字节转为低熵差值 |
| SKIP | 2 | H1 > 7.8 且 H2/H1 > 0.6 | 真随机数据，不压缩 |
| BWT + Huffman | 4 | 默认 | BWT聚拢字串冗余，MTF转小值，哈夫曼收尾 |
| Huffman | 3 | 默认回退（BWT无优势时） | 纯哈夫曼，无变换 |

> 关键设计：DPCM 需要 `H1 > 6.5` 确保字节覆盖足够宽的数值范围。UTF-8 中文虽 H2 低（字节序列有结构规律），但 H1 仅 ~5.6——字节已聚簇，DPCM 无效。H1 下限正确区分"数值连续性"和"结构性相关"。

### 数据流

```
原始文件 → 熵变自适应分块 → 逐块计算H1/H2 → 策略决策 → 编码 → 打包(.loc)
                                                    │
                          ┌─────────────────────────┼─────────────────────────┐
                          ▼                         ▼                         ▼
                     RLE编码              DPCM → Huffman编码            try_bwt_vs_huffman()
                   (极度重复)              (数值连续信号)               BWT→MTF→Huffman vs 纯Huffman
                                                                          自动选更优者
```

### 创新点

1. **二阶条件熵（H2）识别马尔可夫链特性**：H2 << H1 时 DPCM 差分编码大幅降熵
2. **熵变自适应分块**：滑动窗口检测 H1 变化，在特征切换处自动切开，无需固定块大小
3. **BWT（Burrows-Wheeler变换）处理文本**：将字串重复转化为字节游程，突破单字节频率天花板

## 快速开始

### 环境要求

- Python 3.9+
- matplotlib（可选，仅评估脚本需要）：`pip install matplotlib`

### 压缩文件

```bash
python main.py compress <输入文件> <输出文件>
```

示例：
```bash
python main.py compress test_text.txt test_text.txt.loc
```

### 解压文件

```bash
python main.py decompress <输入文件> <输出文件>
```

示例：
```bash
python main.py decompress test_text.txt.loc restored.txt
```

### 验证无损

```bash
python main.py verify test_text.txt restored.txt
```

## 运行评估

```bash
python evaluator.py
```

生成6个测试文件（全零/英文/中文/正弦信号/Lena图像/随机），对比 LOC-COMP / zlib / bzip2 / lzma / Pure Huffman 共5种方案，输出 Markdown 表格和 `result.png`。

## 项目结构

| 文件 | 职责 | 关键函数/常量 |
|:-----|:-----|:-----|
| `entropy_utils.py` | 熵计算引擎 + 自适应分块 | `calculate_h1()`, `calculate_h2()`, `chunk_by_entropy()` |
| `basic_codecs.py` | 所有编解码器 | `rle_encode/decode`, `dpcm_encode/decode`, `huffman_encode/decode`, `bwt_encode/decode`, `mtf_encode/decode` |
| `decision_engine.py` | 策略决策核心 | `decide_strategy()` — 输入H1/H2，返回策略代号(0-4) |
| `archive_handler.py` | .loc 文件打包/解包 | `pack_blocks()`, `unpack_to_bytes()` |
| `main.py` | CLI 主控制器 | `compress_file()`, `decompress_file()`, `verify_files()` |
| `evaluator.py` | 评测与可视化 | 生成测试文件、对比压缩率、绘制 `result.png` |
| `README.md` | 本文档 | 项目说明与使用指南 |

### 各文件详细说明

**entropy_utils.py** — 信息论底层。`calculate_h1()` 根据字节频率计算香农熵，`calculate_h2()` 根据相邻字节对计算条件熵。

`chunk_by_entropy()` 基于双熵联合检测的内容自适应分块，三项设计：

1. **双熵联合检测**：滑动窗口（512B，步长 256B）同时计算局部 H1 和 H2，任一偏离基线超过阈值（ΔH1>1.5 或 ΔH2>1.0）即切开。H2 对游程边界（H2≈0→H2>0）比 H1 更敏感。

2. **指数平滑基线（EMA）**：窗口通过检测后，基线按 `baseline = 0.3×window + 0.7×baseline` 更新，而非保持不变。防止长文件缓慢渐变导致初始基线失配积累。

3. **自适应最小块**：`adaptive_min = max(128, min(n//20, 512))`，大文件用 512B 最小块保证熵估计可靠，小文件按 1/20 缩放避免块数过少。

最大块固定为 8192B，防止单块过大影响决策粒度。同策略的相邻数据（如同为 RLE 的长游程）自然合并，省去块头开销。

**basic_codecs.py** — 全部压缩算法。包含 RLE（游程编码，[计数][字节]对）、DPCM（差分编码，相邻字节差值模256）、规范霍夫曼（含码表序列化头）、BWT（Burrows-Wheeler变换，惰性比较排序，内存 300KB/块）、MTF（Move-to-Front，将BWT输出转为小值序列）。

**decision_engine.py** — 压缩器"大脑"。`decide_strategy(h1, h2)` 按优先级判断：RLE（极低熵）→ DPCM_HUF（高H1+强序列相关，H1>6.5且H2/H1<0.6）→ SKIP（真随机）→ 默认（BWT/Huffman选优）。DPCM 新增 H1>6.5 下限，防止 UTF-8 中文等"结构性相关但数值不连续"的数据被误判。

**archive_handler.py** — .loc 文件格式定义。魔数 `LOC`(3B)+版本(1B)+块数(4B)为文件头，每块包含原始长度、策略ID、H1值、压缩后长度、压缩数据。解包时根据策略ID自动调用对应解码器。

**main.py** — 命令行入口。支持 `compress`、`decompress`、`verify` 三个子命令。压缩流程：读文件→`chunk_by_entropy`分块→逐块计算H1/H2→`decide_strategy`决策→编码→打包写入。

**evaluator.py** — 独立评测脚本。生成8个测试文件，用5种方案压缩，输出压缩率+耗时双表格、`result.png`。同时验证无损往返。

## 文件格式

LOC-COMP 使用自定义二进制格式（`.loc`），大端字节序：

```
魔数 "LOC" (3B) | 版本 0x01 (1B) | 总块数 (4B, uint32)
每块：
  原始长度 (4B, uint32) | 策略ID (1B, uint8) | H1值 (4B, float32)
  压缩后长度 (4B, uint32) | 压缩数据 (变长)
```

## 当前性能

| 测试文件 | 大小 | LOC-COMP | zlib | bzip2 | lzma | Pure Huff |
|:---------|:----:|:--------:|:----:|:-----:|:----:|:---------:|
| 多值长重复 | 85KB | 1.0% | 0.2% | **0.3%** | **0.3%** | 52.1% |
| 圣经 (英文) | 300KB | 36.2% | 28.6% | **21.1%** | 24.3% | 56.8% |
| 活着 (中文) | 304KB | 47.1% | 38.1% | **28.6%** | 31.4% | 71.9% |
| 正弦+高斯噪声 | 100KB | 81.0% | 99.4% | 80.7% | **80.1%** | 99.8% |
| Lena 图像 | 65KB | 71.4% | 84.8% | **69.9%** | 70.9% | 93.9% |
| 随机数据 | 10KB | 105.3% | **100.1%** | 104.9% | 100.6% | 105.1% |
| 混合1: 文本+随机 | 100KB | 51.1% | 24.0% | 25.3% | **22.8%** | 71.1% |
| 混合2: 零+信号 | 100KB | 44.6% | 44.7% | **35.4%** | 35.8% | 57.2% |

- 多值长重复 LOC-COMP 达 1.0%（RLE），H2≈0 辅助判决，85KB → 847B
- 混合2 上 LOC-COMP 与 zlib 基本持平（44.6% vs 44.7%）
- 加噪信号 H2/H1=0.75 > 0.6，DPCM 被噪声正确关闭

## 许可证

本项目仅用于教育目的（信息论课程大作业）。
