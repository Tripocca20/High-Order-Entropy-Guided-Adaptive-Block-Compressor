#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
模块 C：智能决策引擎 (decision_engine.py)
==========================================
依据一阶熵 (H1) 和二阶条件熵 (H2) 做出每块的压缩策略路由决策。
这是整个 LOC-COMP 压缩器的"大脑"。

策略代号:
  0 = RLE          (游程编码)      — 适用于极度重复数据
  1 = DPCM_HUF     (差分+霍夫曼)   — 适用于具有强数值序列相关性的数据(如图像/信号)
  2 = SKIP         (不压缩)        — 适用于接近随机的数据
  3 = HUFFMAN_ONLY (纯霍夫曼)      — 保留，供极端情况回退
  4 = BWT_HUF      (BWT+MTF+霍夫曼) — 中熵默认，利用BWT聚拢字串冗余
"""

# 策略常量定义
RLE = 0
DPCM_HUF = 1
SKIP = 2
HUFFMAN_ONLY = 3
BWT_HUF = 4

# 决策阈值常量（可在调参时修改）
H1_RANDOM_THRESHOLD = 7.8       # H1 高于此值视为接近随机
H1_REPETITIVE_THRESHOLD = 1.5   # H1 低于此值 → RLE（单值重复）
H2_RLE_THRESHOLD = 0.1          # H2 接近 0 → 长游程，即使 H1>1.5 也走 RLE
H1_DPCM_MIN_THRESHOLD = 6.5     # H1 高于此值才考虑 DPCM（字节需覆盖足够宽的数值范围）
H2_RATIO_THRESHOLD = 0.6        # H2/H1 比率低于此值说明存在强序列相关性


def decide_strategy(h1: float, h2: float) -> int:
    """
    根据一阶熵和二阶条件熵决定最优压缩策略。

    决策逻辑（按优先级排序）:

    1. RLE (h1 < 1.5):
       - 当一阶熵极低时，数据中存在大量重复模式。
       - RLE 对此类数据极为高效（每个重复游程仅需 2 字节表示）。

    2. DPCM_HUF (h1 > 6.5 且 h2 < h1 * 0.6):
       - DPCM 差分编码的前提：原始字节必须覆盖足够宽的数值范围
         （H1 高），但相邻值间又存在数值连续性（H2 低）。
       - 典型场景是正弦波信号（H1≈7.9, H2≈4.0）——256 个值均匀
         分布在 0-255，相邻采样点差值很小。DPCM 将高熵字节序列
         转为低熵差值序列，哈夫曼再编码效果显著。
       - 为什么加 H1 > 6.5 下限？UTF-8 中文字节序列的 H2 也低
         （E4-E9 开头→80-BF 后续，结构性相关），但 H1 只有 ~5.6——
         字节本身已聚簇，DPCM 无法进一步降熵。H1 下限正确排除了
         这种"低熵但结构相关"的数据。

    3. SKIP (h1 > 7.8 且 h2 > h1 * 0.6):
       - 真正随机数据的特征：既没有频率冗余（H1 接近 8.0），
         也没有序列冗余（H2 接近 H1，条件不确定性不降低）。

    4. 默认兜底 (HUFFMAN_ONLY):
       - 对于中等熵值的数据（如文本），使用 BWT+Huffman。
         调用方通过 try_bwt_vs_huffman 实际编码比较后选择。

    参数:
        h1: 一阶香农熵 (0.0 ~ 8.0)
        h2: 二阶条件熵 (0.0 ~ 8.0)

    返回:
        int: 策略代号 (RLE=0, DPCM_HUF=1, SKIP=2, HUFFMAN_ONLY=3)
    """
    # RLE: 极低熵（单值居多）或 H2≈0（多值长游程，给定前字节几乎确定后字节）
    if h1 < H1_REPETITIVE_THRESHOLD or h2 < H2_RLE_THRESHOLD:
        return RLE

    # 高熵 + 强数值序列相关 → DPCM（需 H1 够高，排除 UTF-8 中文等结构性相关）
    if h1 > H1_DPCM_MIN_THRESHOLD and h2 < h1 * H2_RATIO_THRESHOLD:
        return DPCM_HUF

    # 真正随机 → SKIP（H1 高且 H2/H1 也高，既没有频率冗余也没有序列冗余）
    if h1 > H1_RANDOM_THRESHOLD and h2 > h1 * H2_RATIO_THRESHOLD:
        return SKIP

    # 默认兜底：BWT+Huffman
    return BWT_HUF


# ============================================================================
# 内嵌自测
# ============================================================================
if __name__ == "__main__":
    print("=" * 60)
    print("决策引擎 — 内嵌自测")
    print("=" * 60)

    # 测试 1: 高熵随机数据（H1 高且 H2/H1 也高）→ SKIP
    s = decide_strategy(7.9, 7.8)
    assert s == SKIP, f"H1=7.9,H2=7.8 应返回SKIP，实际: {s}"
    print(f"✓ 真随机(H1=7.9, H2=7.8, 比率={7.8/7.9:.2f}) → SKIP (策略{s})")

    # 测试 2: 极低熵重复数据 → RLE
    s = decide_strategy(0.5, 0.3)
    assert s == RLE, f"H1=0.5 应返回RLE，实际: {s}"
    print(f"✓ 低熵(H1=0.5, H2=0.3) → RLE (策略{s})")

    # 测试 3: 低 H2/H1 但 H1≤6.5 → 默认 BWT
    s = decide_strategy(4.5, 1.5)
    assert s == BWT_HUF, f"低H2/H1但H1≤6.5应默认BWT，实际: {s}"
    print(f"✓ 中低熵(H1=4.5, H2=1.5) → BWT_HUF (策略{s})")

    # 测试 4: 高 H1 低 H2（信号类）→ DPCM_HUF
    s = decide_strategy(7.9, 4.0)
    assert s == DPCM_HUF, f"高H1低H2应返回DPCM_HUF，实际: {s}"
    print(f"✓ 信号(H1=7.9, H2=4.0, 比率={4.0/7.9:.2f}) → DPCM_HUF (策略{s})")

    # 测试 4b: 中文类 — H1≤6.5 → 不走 DPCM，走默认 BWT
    s = decide_strategy(5.6, 2.9)
    assert s == BWT_HUF, f"中文应默认BWT，实际: {s}"
    print(f"✓ 中文(H1=5.6, H2=2.9, H1≤6.5) → BWT_HUF (策略{s})")

    # 测试 5: 普通数据 → BWT_HUF（默认路径）
    s = decide_strategy(5.0, 4.0)
    assert s == BWT_HUF, f"应返回BWT_HUF，实际: {s}"
    print(f"✓ 普通(H1=5.0, H2=4.0) → BWT_HUF (策略{s})")

    # 测试 6: 边界 — H1=7.8, H2=5.0 → BWT_HUF
    s = decide_strategy(7.8, 5.0)
    assert s == BWT_HUF, f"H1=7.8,H2=5.0应返回BWT_HUF，实际: {s}"
    print(f"✓ 边界(H1=7.8, H2=5.0) → BWT_HUF (策略{s})")

    print("=" * 60)
    print("全部测试通过！决策引擎工作正常。")
    print("=" * 60)
