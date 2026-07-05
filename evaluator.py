#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
模块 F：评估与可视化工具 (evaluator.py)
=========================================
独立运行脚本，用于验证 LOC-COMP 的创新性能。

功能:
  1. 自动生成/读取 6 个测试文件:
     - test_zero.bin:     低熵文件（全0x00）
     - test_text.txt:     英文文本
     - test_chinese.txt:  中文文本（UTF-8）
     - test_signal.bin:   正弦波信号（强序列数值相关性）
     - test_lena.raw:     灰度图像 Lena（256×256, 8-bit）
     - test_random.bin:   高熵随机数据

  2. 对比 5 种压缩方案:
     - LOC-COMP:     本压缩器（熵变分块 + 多策略自适应）
     - zlib (gzip):  Deflate, 最高压缩级别
     - bzip2:        同样基于 BWT, 与 LOC-COMP 的 BWT 路径对标
     - lzma:         LZ77 + 区间编码, 当前标准库最强通用压缩
     - Pure Huffman: 纯霍夫曼编码（无分块自适应, 基准参照）

  3. 输出:
     - Markdown 格式对比表格
     - result.png 柱状对比图（需 matplotlib）
"""

import sys
import os
import struct
import time
import zlib
import bz2
import lzma
import random

# 将当前目录加入导入路径，确保能找到项目模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from entropy_utils import calculate_h1, calculate_h2, chunk_by_entropy
from decision_engine import decide_strategy, RLE, DPCM_HUF, SKIP, BWT_HUF
from basic_codecs import rle_encode, dpcm_encode, huffman_encode, huffman_decode, bwt_encode, mtf_encode
from archive_handler import pack_blocks, unpack_to_bytes


# ============================================================================
# 压缩函数
# ============================================================================

def loc_compress(data: bytes) -> bytes:
    """LOC-COMP 压缩（熵变分块 + 多策略自适应）。"""
    chunks = chunk_by_entropy(data)
    blocks_data = []

    for block in chunks:
        h1 = calculate_h1(block)
        h2 = calculate_h2(block)
        strategy = decide_strategy(h1, h2)

        if strategy == SKIP:
            compressed = block
        elif strategy == RLE:
            compressed = rle_encode(block)
        elif strategy == DPCM_HUF:
            compressed = huffman_encode(dpcm_encode(block))
        else:  # BWT_HUF
            strategy = BWT_HUF
            compressed = huffman_encode(mtf_encode(bwt_encode(block)))

        blocks_data.append({
            "original_len": len(block),
            "strategy": strategy,
            "h1": h1,
            "compressed_data": compressed,
        })

    return pack_blocks(blocks_data)


def pure_huffman_compress(data: bytes) -> bytes:
    """纯霍夫曼编码（不分块，不决策，整体一次编码）。"""
    return huffman_encode(data)


# ============================================================================
# 测试文件生成
# ============================================================================

def generate_test_files():
    """生成/读取测试文件。返回 (显示名称, 文件路径, 原始数据) 列表。"""
    import math as _math
    test_dir = os.path.dirname(os.path.abspath(__file__))
    files = []

    # ---- 1. 多值长重复数据 (~100KB) ----
    # 不同字节值的超长游程交替，模拟调色板索引图、标签编码序列等
    path0 = os.path.join(test_dir, "test_repeat.bin")
    random.seed(7)
    data0 = bytearray()
    # 生成约20段不同字节值的游程，每段2KB~8KB
    for _ in range(20):
        run_byte = random.randint(0, 255)
        run_len = random.randint(2048, 8192)
        data0.extend(bytes([run_byte]) * run_len)
    data0 = bytes(data0[:102400])
    with open(path0, "wb") as f:
        f.write(data0)
    files.append(("多值长重复 (低熵)", path0, data0))

    # ---- 2. 英文文本 (圣经, 取前300KB) ----
    path1 = os.path.join(test_dir, "test_text.txt")
    bible_path = os.path.join(test_dir, "bible.txt")
    BIBLE_SIZE = 307200  # 300KB sample
    if os.path.exists(bible_path):
        with open(bible_path, "rb") as f:
            data1 = f.read(BIBLE_SIZE)
    else:
        data1 = b"The quick brown fox jumps over the lazy dog. " * 5000
    with open(path1, "wb") as f:
        f.write(data1)
    files.append(("bible.txt (英文)", path1, data1))

    # ---- 2. 中文文本 (活着, 全文) ----
    path2 = os.path.join(test_dir, "test_chinese.txt")
    huozhe_path = os.path.join(test_dir, "活着.txt")
    if os.path.exists(huozhe_path):
        with open(huozhe_path, "rb") as f:
            data2 = f.read()
    else:
        data2 = "中文测试数据".encode("utf-8") * 10000
    with open(path2, "wb") as f:
        f.write(data2)
    files.append(("活着.txt (中文)", path2, data2))

    # ---- 3. 带高斯白噪声的正弦信号 (~100KB) ----
    path3 = os.path.join(test_dir, "test_signal_noisy.bin")
    random.seed(42)
    SIG_SIZE = 102400
    data3 = bytearray()
    for i in range(SIG_SIZE):
        val = (
            128.0
            + 80.0 * _math.sin(i * 2.0 * _math.pi / 137.0)
            + 35.0 * _math.sin(i * 2.0 * _math.pi / 53.0)
            + 15.0 * _math.sin(i * 2.0 * _math.pi / 17.0)
            + random.gauss(0.0, 12.0)   # 高斯白噪声 σ=12
        )
        data3.append(max(0, min(255, int(val))))
    data3 = bytes(data3)
    with open(path3, "wb") as f:
        f.write(data3)
    files.append(("正弦+噪声 (信号)", path3, data3))

    # ---- 4. 灰度图像 Lena (256×256, 8-bit) ----
    path4 = os.path.join(test_dir, "test_lena.raw")
    bmp_path = os.path.join(test_dir, "lena.bmp")
    if os.path.exists(bmp_path):
        with open(bmp_path, "rb") as f:
            bmp_data = f.read()
        data_offset = struct.unpack("<I", bmp_data[10:14])[0]
        data4 = bmp_data[data_offset:]
        with open(path4, "wb") as f:
            f.write(data4)
    else:
        print("  [警告] lena.bmp 未找到, 使用合成灰度图代替", file=sys.stderr)
        data4 = bytearray()
        for y in range(256):
            for x in range(256):
                cx, cy = 128, 128
                d = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
                ripple = int(30 * _math.sin(d / 3.0))
                val = max(0, min(255, 200 - int(d * 1.2) + ripple))
                data4.append(val)
        data4 = bytes(data4)
        with open(path4, "wb") as f:
            f.write(data4)
    files.append(("test_lena.raw (图像)", path4, data4))

    # ---- 5. 高熵随机数据 (10KB) ----
    path5 = os.path.join(test_dir, "test_random.bin")
    random.seed(42)
    data5 = bytes(random.randint(0, 255) for _ in range(10240))
    with open(path5, "wb") as f:
        f.write(data5)
    files.append(("test_random.bin (随机)", path5, data5))

    # ---- 6. 混合数据1: 文本+随机交替 (~100KB) ----
    # 模拟嵌入二进制数据的文件格式（如含图片附件的文档）
    path6 = os.path.join(test_dir, "test_mixed1.bin")
    MIX_SIZE = 102400
    data6 = bytearray()
    # 用圣经片段作为文本块
    text_block = data1[:8192] if len(data1) >= 8192 else data1
    random.seed(100)
    while len(data6) < MIX_SIZE:
        data6.extend(text_block)                          # 8KB 文本
        data6.extend(bytes(random.randint(0, 255) for _ in range(2048)))  # 2KB 随机
    data6 = bytes(data6[:MIX_SIZE])
    with open(path6, "wb") as f:
        f.write(data6)
    files.append(("混合1:文本+随机", path6, data6))

    # ---- 7. 混合数据2: 重复零+正弦交替 (~100KB) ----
    # 模拟带校准区间的传感器数据日志
    path7 = os.path.join(test_dir, "test_mixed2.bin")
    data7 = bytearray()
    random.seed(200)
    zero_block = b"\x00" * 4096  # 4KB 全零（校准区间）
    phase = 0
    while len(data7) < MIX_SIZE:
        data7.extend(zero_block)
        # 4KB 带噪正弦片段
        for _ in range(4096):
            val = (
                128.0
                + 70.0 * _math.sin(phase * 2.0 * _math.pi / 97.0)
                + random.gauss(0.0, 8.0)
            )
            data7.append(max(0, min(255, int(val))))
            phase += 1
    data7 = bytes(data7[:MIX_SIZE])
    with open(path7, "wb") as f:
        f.write(data7)
    files.append(("混合2:零+信号", path7, data7))

    return files


# ============================================================================
# 主评估流程
# ============================================================================

def evaluate():
    """运行完整评估流程。"""
    print("=" * 90)
    print("LOC-COMP 压缩器 — 性能评估 (5 方案 × 8 文件)")
    print("=" * 90)

    # 生成测试文件
    print("\n[1/4] 生成测试文件...")
    test_files = generate_test_files()
    for name, path, data in test_files:
        print(f"  ✓ {name}: {len(data)} 字节 → {path}")

    # 运行压缩对比
    print(f"\n[2/4] 运行压缩对比 (LOC-COMP / zlib / bzip2 / lzma / Pure Huffman)...")
    results = []

    for name, path, original_data in test_files:
        original_size = len(original_data)

        def ratio(s):
            return s / original_size if original_size > 0 else 0

        # LOC-COMP
        t0 = time.perf_counter()
        loc_packed = loc_compress(original_data)
        loc_time = time.perf_counter() - t0
        loc_size = len(loc_packed)

        # zlib
        t0 = time.perf_counter()
        zlib_packed = zlib.compress(original_data, level=9)
        zlib_time = time.perf_counter() - t0
        zlib_size = len(zlib_packed)

        # bzip2
        t0 = time.perf_counter()
        bz2_packed = bz2.compress(original_data, compresslevel=9)
        bz2_time = time.perf_counter() - t0
        bz2_size = len(bz2_packed)

        # lzma
        t0 = time.perf_counter()
        lzma_packed = lzma.compress(original_data)
        lzma_time = time.perf_counter() - t0
        lzma_size = len(lzma_packed)

        # Pure Huffman
        t0 = time.perf_counter()
        huff_packed = pure_huffman_compress(original_data)
        huff_time = time.perf_counter() - t0
        huff_size = len(huff_packed)

        # ---- 解压耗时 ----
        t0 = time.perf_counter()
        _ = unpack_to_bytes(loc_packed)
        loc_dtime = time.perf_counter() - t0

        t0 = time.perf_counter()
        _ = zlib.decompress(zlib_packed)
        zlib_dtime = time.perf_counter() - t0

        t0 = time.perf_counter()
        _ = bz2.decompress(bz2_packed)
        bz2_dtime = time.perf_counter() - t0

        t0 = time.perf_counter()
        _ = lzma.decompress(lzma_packed)
        lzma_dtime = time.perf_counter() - t0

        t0 = time.perf_counter()
        _ = huffman_decode(huff_packed)
        huff_dtime = time.perf_counter() - t0

        # H1 / H2
        h1 = calculate_h1(original_data)
        h2 = calculate_h2(original_data)

        results.append({
            "name": name,
            "original_size": original_size,
            "h1": h1,
            "h2": h2,
            "loc_size": loc_size,    "loc_ratio": ratio(loc_size),   "loc_time": loc_time,
            "zlib_size": zlib_size,  "zlib_ratio": ratio(zlib_size), "zlib_time": zlib_time,
            "bz2_size": bz2_size,    "bz2_ratio": ratio(bz2_size),   "bz2_time": bz2_time,
            "lzma_size": lzma_size,  "lzma_ratio": ratio(lzma_size), "lzma_time": lzma_time,
            "huff_size": huff_size,  "huff_ratio": ratio(huff_size), "huff_time": huff_time,
            "loc_dtime": loc_dtime, "zlib_dtime": zlib_dtime, "bz2_dtime": bz2_dtime,
            "lzma_dtime": lzma_dtime, "huff_dtime": huff_dtime,
        })

        def fmt_time(t):
            return f"{t*1000:.0f}ms" if t < 1.0 else f"{t:.1f}s"

        print(f"  ✓ {name}: 原始={original_size}B | "
              f"LOC={loc_size}B {fmt_time(loc_time)} | "
              f"zlib={zlib_size}B {fmt_time(zlib_time)} | "
              f"bz2={bz2_size}B {fmt_time(bz2_time)} | "
              f"lzma={lzma_size}B {fmt_time(lzma_time)} | "
              f"Huff={huff_size}B {fmt_time(huff_time)}")

    # 验证无损
    print(f"\n[3/4] 验证无损压缩...")
    for name, path, original_data in test_files:
        packed = loc_compress(original_data)
        restored = unpack_to_bytes(packed)
        assert restored == original_data, f"{name}: 解压后数据不一致！"
        print(f"  ✓ {name}: 往返验证通过")

    # 输出 Markdown 表格
    print(f"\n[4/4] 评估结果\n")
    print_markdown_table(results)
    print_time_table(results)
    print_decompress_time_table(results)

    # 绘制柱状图
    try:
        plot_results(results)
        print("\n[图表] result.png 已生成。")
    except ImportError:
        print("\n[警告] matplotlib 未安装，跳过图表生成。")
        print("  安装方法: pip install matplotlib")
    except Exception as e:
        print(f"\n[警告] 图表生成失败: {e}")


# ============================================================================
# Markdown 表格输出
# ============================================================================

def print_markdown_table(results):
    """输出 Markdown 格式的 5 方案对比表格。"""
    print("## 压缩性能对比 (5 方案)")
    print()
    print("| 测试文件 | 大小 | H1 | H2 | LOC-COMP | zlib | bzip2 | lzma | Pure Huff |")
    print("|:---------|:----:|:--:|:--:|:--------:|:----:|:-----:|:----:|:---------:|")

    best = {"loc": 0, "zlib": 0, "bz2": 0, "lzma": 0, "huff": 0}

    for r in results:
        loc_s  = f"{r['loc_size']}B ({r['loc_ratio']:.1%})"
        zlib_s = f"{r['zlib_size']}B ({r['zlib_ratio']:.1%})"
        bz2_s  = f"{r['bz2_size']}B ({r['bz2_ratio']:.1%})"
        lzma_s = f"{r['lzma_size']}B ({r['lzma_ratio']:.1%})"
        huff_s = f"{r['huff_size']}B ({r['huff_ratio']:.1%})"

        # 标记最优
        ratios = {
            "loc": r['loc_ratio'], "zlib": r['zlib_ratio'],
            "bz2": r['bz2_ratio'], "lzma": r['lzma_ratio'], "huff": r['huff_ratio'],
        }
        min_key = min(ratios, key=ratios.get)

        for key, label in [("loc", loc_s), ("zlib", zlib_s), ("bz2", bz2_s),
                           ("lzma", lzma_s), ("huff", huff_s)]:
            if key == min_key:
                locals()[f"{key}_s"] = f"**{label}** ✓"
                best[key] += 1

        print(f"| {r['name']} | {r['original_size']}B | {r['h1']} | {r['h2']} | "
              f"{loc_s} | {zlib_s} | {bz2_s} | {lzma_s} | {huff_s} |")

    print()
    print(f"- LOC-COMP 最优: {best['loc']}/{len(results)} | "
          f"zlib 最优: {best['zlib']}/{len(results)} | "
          f"bzip2 最优: {best['bz2']}/{len(results)} | "
          f"lzma 最优: {best['lzma']}/{len(results)} | "
          f"Pure Huffman 最优: {best['huff']}/{len(results)}")
    print()


# ============================================================================
# 耗时汇总
# ============================================================================

def print_time_table(results):
    """输出压缩耗时对比表格。"""
    print("## 压缩耗时对比")

    def fmt(t):
        return f"{t*1000:.0f}ms" if t < 1.0 else f"{t:.1f}s"

    # 表头
    header = "| 测试文件 | LOC-COMP | zlib | bzip2 | lzma | Pure Huff |"
    sep    = "|:---------|:--------:|:----:|:-----:|:----:|:---------:|"
    print(header)
    print(sep)

    fastest = {"loc": 0, "zlib": 0, "bz2": 0, "lzma": 0, "huff": 0}

    for r in results:
        times = {
            "loc": r["loc_time"], "zlib": r["zlib_time"],
            "bz2": r["bz2_time"], "lzma": r["lzma_time"], "huff": r["huff_time"],
        }
        min_key = min(times, key=times.get)

        loc_s  = f"**{fmt(r['loc_time'])}** ✓" if min_key == "loc" else fmt(r["loc_time"])
        zlib_s = f"**{fmt(r['zlib_time'])}** ✓" if min_key == "zlib" else fmt(r["zlib_time"])
        bz2_s  = f"**{fmt(r['bz2_time'])}** ✓" if min_key == "bz2" else fmt(r["bz2_time"])
        lzma_s = f"**{fmt(r['lzma_time'])}** ✓" if min_key == "lzma" else fmt(r["lzma_time"])
        huff_s = f"**{fmt(r['huff_time'])}** ✓" if min_key == "huff" else fmt(r["huff_time"])

        if min_key == "loc": fastest["loc"] += 1
        elif min_key == "zlib": fastest["zlib"] += 1
        elif min_key == "bz2": fastest["bz2"] += 1
        elif min_key == "lzma": fastest["lzma"] += 1
        elif min_key == "huff": fastest["huff"] += 1

        print(f"| {r['name']} | {loc_s} | {zlib_s} | {bz2_s} | {lzma_s} | {huff_s} |")

    print()
    print(f"- LOC-COMP 最快: {fastest['loc']}/{len(results)} | "
          f"zlib 最快: {fastest['zlib']}/{len(results)} | "
          f"bzip2 最快: {fastest['bz2']}/{len(results)} | "
          f"lzma 最快: {fastest['lzma']}/{len(results)} | "
          f"Pure Huffman 最快: {fastest['huff']}/{len(results)}")
    print()


def print_decompress_time_table(results):
    """输出解压耗时对比表格。"""
    print("## 解压耗时对比")

    def fmt(t):
        return f"{t*1000:.0f}ms" if t < 1.0 else f"{t:.1f}s"

    header = "| 测试文件 | LOC-COMP | zlib | bzip2 | lzma | Pure Huff |"
    sep    = "|:---------|:--------:|:----:|:-----:|:----:|:---------:|"
    print(header)
    print(sep)

    fastest = {"loc": 0, "zlib": 0, "bz2": 0, "lzma": 0, "huff": 0}

    for r in results:
        times = {
            "loc": r["loc_dtime"], "zlib": r["zlib_dtime"],
            "bz2": r["bz2_dtime"], "lzma": r["lzma_dtime"], "huff": r["huff_dtime"],
        }
        min_key = min(times, key=times.get)

        loc_s  = f"**{fmt(r['loc_dtime'])}** ✓" if min_key == "loc" else fmt(r["loc_dtime"])
        zlib_s = f"**{fmt(r['zlib_dtime'])}** ✓" if min_key == "zlib" else fmt(r["zlib_dtime"])
        bz2_s  = f"**{fmt(r['bz2_dtime'])}** ✓" if min_key == "bz2" else fmt(r["bz2_dtime"])
        lzma_s = f"**{fmt(r['lzma_dtime'])}** ✓" if min_key == "lzma" else fmt(r["lzma_dtime"])
        huff_s = f"**{fmt(r['huff_dtime'])}** ✓" if min_key == "huff" else fmt(r["huff_dtime"])

        if min_key == "loc": fastest["loc"] += 1
        elif min_key == "zlib": fastest["zlib"] += 1
        elif min_key == "bz2": fastest["bz2"] += 1
        elif min_key == "lzma": fastest["lzma"] += 1
        elif min_key == "huff": fastest["huff"] += 1

        print(f"| {r['name']} | {loc_s} | {zlib_s} | {bz2_s} | {lzma_s} | {huff_s} |")

    print()
    print(f"- LOC-COMP 最快: {fastest['loc']}/{len(results)} | "
          f"zlib 最快: {fastest['zlib']}/{len(results)} | "
          f"bzip2 最快: {fastest['bz2']}/{len(results)} | "
          f"lzma 最快: {fastest['lzma']}/{len(results)} | "
          f"Pure Huffman 最快: {fastest['huff']}/{len(results)}")
    print()


# ============================================================================
# 柱状图绘制
# ============================================================================

def plot_results(results):
    """绘制 5 方案柱状对比图并保存为 result.png。"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    names = [r["name"] for r in results]
    n = len(names)
    x = np.arange(n)
    w = 0.15  # 5 组柱子, 缩窄

    schemes = [
        ("LOC-COMP",     [r["loc_ratio"] * 100 for r in results],  "#2196F3"),
        ("zlib (gzip)",  [r["zlib_ratio"] * 100 for r in results], "#4CAF50"),
        ("bzip2",        [r["bz2_ratio"] * 100 for r in results],  "#9C27B0"),
        ("lzma",         [r["lzma_ratio"] * 100 for r in results], "#F44336"),
        ("Pure Huffman", [r["huff_ratio"] * 100 for r in results], "#FF9800"),
    ]

    fig, ax = plt.subplots(figsize=(14, 7))

    for idx, (label, values, color) in enumerate(schemes):
        offset = (idx - 2) * w
        bars = ax.bar(x + offset, values, w, label=label, color=color)
        for bar in bars:
            h = bar.get_height()
            ax.annotate(f"{h:.0f}%", xy=(bar.get_x() + bar.get_width() / 2, h),
                        xytext=(0, 2), textcoords="offset points",
                        ha="center", va="bottom", fontsize=5.5)

    ax.set_ylabel("压缩率 (%)", fontsize=12)
    ax.set_title("LOC-COMP vs zlib vs bzip2 vs lzma vs Pure Huffman 压缩率对比",
                 fontsize=13, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(names, fontsize=8)
    ax.legend(fontsize=9, ncol=3)
    ax.axhline(y=100, color="red", linestyle="--", linewidth=1, alpha=0.5)
    ax.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    output_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "result.png")
    plt.savefig(output_path, dpi=150)
    plt.close()


if __name__ == "__main__":
    evaluate()
