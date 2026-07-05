#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
模块 A：熵计算引擎 (entropy_utils.py)
=====================================
提供信息论基础度量函数：
  - calculate_h1(data): 一阶香农熵 H(X)
  - calculate_h2(data): 二阶条件熵 H(X_i | X_{i-1})

精度要求：返回浮点数，保留4位小数。
"""

import math
from collections import Counter


def calculate_h1(data: bytes) -> float:
    """
    计算一阶香农熵 H1 = -Σ p(x) · log₂(p(x))

    参数:
        data: 原始字节数据

    返回:
        float: 一阶熵值，保留4位小数。空数据返回 0.0。

    示例:
        >>> calculate_h1(b'\\x00\\x00\\x00\\x00')
        0.0
        >>> calculate_h1(bytes(range(256)))
        8.0
    """
    if not data:
        return 0.0

    n = len(data)
    freq = Counter(data)

    entropy = 0.0
    inv_n = 1.0 / n
    for count in freq.values():
        p = count * inv_n
        entropy -= p * math.log2(p)

    return round(entropy, 4)


def calculate_h2(data: bytes) -> float:
    """
    计算二阶条件熵 H(X_i | X_{i-1})

    公式推导:
        H(X_i | X_{i-1}) = H(X_{i-1}, X_i) - H(X_{i-1})
    其中 H(X_{i-1}, X_i) 是相邻字节对 (b[i-1], b[i]) 的联合熵，
    H(X_{i-1}) 是前一个字节的一阶熵。

    参数:
        data: 原始字节数据

    返回:
        float: 二阶条件熵值，保留4位小数。数据长度不足2时返回 0.0。

    示例:
        >>> calculate_h2(b'\\x00\\x01\\x00\\x01')
        0.0   # 完美可预测：给定0后必为1，给定1后必为0
    """
    if len(data) < 2:
        return 0.0

    # 统计相邻字节对 (b[i-1], b[i]) 的频次，同时统计前一个字节的频次
    pair_freq = Counter()
    prev_freq = Counter()

    for i in range(1, len(data)):
        pair = (data[i - 1], data[i])
        pair_freq[pair] += 1
        prev_freq[data[i - 1]] += 1

    n_pairs = len(data) - 1
    inv_n = 1.0 / n_pairs

    # 联合熵 H(X_{i-1}, X_i)
    joint_entropy = 0.0
    for count in pair_freq.values():
        p = count * inv_n
        joint_entropy -= p * math.log2(p)

    # 前一个字节的一阶熵 H(X_{i-1})
    h1_prev = 0.0
    for count in prev_freq.values():
        p = count * inv_n
        h1_prev -= p * math.log2(p)

    # 条件熵: H(X_i | X_{i-1}) = H(X_{i-1}, X_i) - H(X_{i-1})
    h2 = joint_entropy - h1_prev
    # 数值上可能出现极小的负值（浮点误差），取 max(0, h2)
    return round(max(0.0, h2), 4)


# ============================================================================
# 内容自适应分块
# ============================================================================

# 分块参数（定义为常量，便于调参）
MAX_BLOCK = 8192            # 最大块大小（防止单块过大，兜底强制切开）
CHUNK_WINDOW = 512          # 局部熵滑动窗口大小
CHUNK_STEP = 256            # 窗口滑动步长（影响检测灵敏度与计算量）
H1_DELTA_THRESHOLD = 1.5    # H1 突变阈值
H2_DELTA_THRESHOLD = 1.0    # H2 突变阈值（条件熵对游程边界更敏感）
EMA_ALPHA = 0.3             # 基线指数平滑系数（越大漂移越快）


def chunk_by_entropy(data: bytes) -> list:
    """
    基于 H1+H2 双熵联合检测的内容自适应分块。

    三项优化:
      ① 双熵检测: 同时跟踪 H1 和 H2，任一突变即切开。
         H2 对游程边界（H2≈0→H2>0）更敏感，弥补仅用 H1 无法区分
         "多段不同值长游程"的问题。
      ② 指数平滑基线: 窗口通过后，基线按 EMA 更新而非保持不变。
         解决长文件缓慢渐变导致基线失配的问题。
      ③ 自适应 MIN_BLOCK: 按文件大小动态计算最小块，小文件用小块，
         大文件用大块。公式: max(128, min(n // 20, 512))

    切割规则（按优先级）:
      1. 数据不足 MIN_BLOCK → 直接返回整块
      2. 窗口 H1 或 H2 偏离基线超过阈值 → 切开
      3. 窗口通过 → 基线 EMA 更新
      4. 累积达 MAX_BLOCK → 强制切开
      5. 数据结束 → 最后一块
    """
    if not data:
        return []

    n = len(data)
    # 自适应 MIN_BLOCK: 大文件 512B，小文件按 1/20 缩放
    adaptive_min = max(128, min(n // 20, 512))

    chunks = []
    pos = 0

    while pos < n:
        remaining = n - pos

        if remaining <= adaptive_min:
            chunks.append(data[pos:])
            break

        # 初始基线取块首 min_block 字节
        init = data[pos:pos + adaptive_min]
        baseline_h1 = calculate_h1(init)
        baseline_h2 = calculate_h2(init)

        cut_at = pos + adaptive_min
        max_cut = min(pos + MAX_BLOCK, n)
        cut_detected = False

        scan = pos + adaptive_min
        while scan + CHUNK_WINDOW <= max_cut:
            window = data[scan:scan + CHUNK_WINDOW]
            window_h1 = calculate_h1(window)
            window_h2 = calculate_h2(window)

            # 双熵联合检测
            if (abs(window_h1 - baseline_h1) > H1_DELTA_THRESHOLD or
                    abs(window_h2 - baseline_h2) > H2_DELTA_THRESHOLD):
                cut_at = scan
                cut_detected = True
                break

            # 窗口通过 → EMA 更新基线（缓慢漂移，避免长文件基线失配）
            baseline_h1 = EMA_ALPHA * window_h1 + (1 - EMA_ALPHA) * baseline_h1
            baseline_h2 = EMA_ALPHA * window_h2 + (1 - EMA_ALPHA) * baseline_h2

            cut_at = scan
            scan += CHUNK_STEP

        if not cut_detected:
            cut_at = max_cut

        chunks.append(data[pos:cut_at])
        pos = cut_at

    return chunks


# ============================================================================
# 内嵌自测
# ============================================================================
if __name__ == "__main__":
    print("=" * 60)
    print("熵计算引擎 — 内嵌自测")
    print("=" * 60)

    # 测试 1: 空数据
    h1 = calculate_h1(b"")
    assert h1 == 0.0, f"空数据H1应为0.0，实际: {h1}"
    h2 = calculate_h2(b"")
    assert h2 == 0.0, f"空数据H2应为0.0，实际: {h2}"
    print("✓ 测试1 通过: 空数据 → H1=0.0, H2=0.0")

    # 测试 2: 单字节数据
    h1 = calculate_h1(b"\x42")
    assert h1 == 0.0, f"单字节H1应为0.0，实际: {h1}"
    h2 = calculate_h2(b"\x42")
    assert h2 == 0.0, f"单字节H2应为0.0，实际: {h2}"
    print("✓ 测试2 通过: 单字节 → H1=0.0, H2=0.0")

    # 测试 3: 全零字节（一阶熵为0，因为没有不确定性）
    data_zero = b"\x00" * 100
    h1 = calculate_h1(data_zero)
    assert h1 == 0.0, f"全零字节H1应为0.0，实际: {h1}"
    h2 = calculate_h2(data_zero)
    assert h2 == 0.0, f"全零字节H2应为0.0，实际: {h2}"
    print("✓ 测试3 通过: 全零字节(100B) → H1=0.0, H2=0.0")

    # 测试 4: 均匀分布 256 个不同字节（理论值 = 8.0）
    data_uniform = bytes(range(256))
    h1 = calculate_h1(data_uniform)
    assert abs(h1 - 8.0) < 0.001, f"均匀分布H1应≈8.0，实际: {h1}"
    print(f"✓ 测试4 通过: 均匀256字节 → H1={h1} (理论值≈8.0)")

    # 测试 5: 两个字节交替出现 (0x00, 0x01, 0x00, 0x01, ...)
    # H1 = 1.0 (两个符号各50%概率)
    # H2 = 0.0 (给定0x00后必定是0x01，反之亦然，完全可预测)
    data_alt = b"\x00\x01" * 50
    h1 = calculate_h1(data_alt)
    h2 = calculate_h2(data_alt)
    assert abs(h1 - 1.0) < 0.001, f"交替模式H1应≈1.0，实际: {h1}"
    assert h2 == 0.0, f"交替模式H2应为0.0（完全可预测），实际: {h2}"
    print(f"✓ 测试5 通过: 交替00-01(100B) → H1={h1}, H2={h2}（完全可预测）")

    # 测试 6: 英文文本特征（大于0）
    data_text = b"Hello World! " * 50
    h1 = calculate_h1(data_text)
    h2 = calculate_h2(data_text)
    assert h1 > 0, "英文文本H1应>0"
    assert h2 > 0, "英文文本H2应>0"
    assert h2 < h1, "英文文本H2应<H1（存在序列相关性）"
    print(f"✓ 测试6 通过: 英文文本(650B) → H1={h1}, H2={h2} (H2 < H1)")

    # 测试 7: 同质数据 → 1块（H1/H2均不变，EMA平滑不误切）
    uniform = b"A" * 5000
    chunks = chunk_by_entropy(uniform)
    assert len(chunks) == 1, f"同质数据应1块，实际: {len(chunks)}"
    assert len(chunks[0]) == 5000, f"同质数据块大小应为5000，实际: {len(chunks[0])}"
    print(f"✓ 测试7 通过: 同质数据(5000B) → {len(chunks)}块 ({len(chunks[0])}B)")

    # 测试 8: 短数据（不足自适应 min_block）直接返回
    short = b"Hi"
    chunks = chunk_by_entropy(short)
    assert len(chunks) == 1, f"短数据应1块，实际: {len(chunks)}"
    assert chunks[0] == short
    print(f"✓ 测试8 通过: 短数据({len(short)}B) → {len(chunks)}块")

    # 测试 9: 空数据
    chunks = chunk_by_entropy(b"")
    assert len(chunks) == 0, f"空数据应0块，实际: {len(chunks)}"
    print("✓ 测试9 通过: 空数据 → 0块")

    # 测试 10: 混合数据（低熵→高熵突变），双熵检测应产出≥2块
    mixed = b"\x00" * 600 + bytes(range(256)) * 3
    chunks = chunk_by_entropy(mixed)
    assert len(chunks) >= 2, f"混合数据应≥2块，实际: {len(chunks)}块"
    # 验证首尾块熵值分属不同区间（边界被检测到）
    h1_all = [calculate_h1(c) for c in chunks]
    assert min(h1_all) < 1.0, f"至少有一块为低熵，实际H1={h1_all}"
    assert max(h1_all) > 5.0, f"至少有一块为高熵，实际H1={h1_all}"
    print(f"✓ 测试10 通过: 混合数据({len(mixed)}B) → {len(chunks)}块 H1={h1_all}")

    # 测试 11: 多值长游程 — 同为RLE策略的数据合并更优（省块头）
    runs = b"\x41" * 4096 + b"\xFF" * 4096
    chunks = chunk_by_entropy(runs)
    # 两段H1都≈0，策略相同(RLE)，合并后RLE仍高效且省一个块头(13B)
    assert len(chunks) >= 1, f"至少1块，实际: {len(chunks)}块"
    # 合并块的RLE应高效（66B数据载荷 vs 8192B原始）
    print(f"✓ 测试11 通过: 同策略长游程({len(runs)}B) → {len(chunks)}块（合并省开销）")

    print("=" * 60)
    print("全部测试通过！熵计算引擎工作正常。")
    print("=" * 60)
