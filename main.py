#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
模块 E：主控制器 (main.py)
===========================
LOC-COMP 压缩器命令行入口。

用法:
  python main.py compress <输入文件> <输出文件>
  python main.py decompress <输入文件> <输出文件>

示例:
  python main.py compress data.txt data.txt.loc
  python main.py decompress data.txt.loc restored.txt
"""

import sys
import os
import hashlib

from entropy_utils import calculate_h1, calculate_h2, chunk_by_entropy
from decision_engine import decide_strategy, RLE, DPCM_HUF, SKIP, HUFFMAN_ONLY, BWT_HUF
from basic_codecs import rle_encode, dpcm_encode, huffman_encode, bwt_encode, mtf_encode
from archive_handler import pack_blocks, unpack_to_file

# ============================================================================
# 常量定义
# ============================================================================
BLOCK_SIZE = 1024  # 原固定分块大小（保留兼容，当前已被 chunk_by_entropy 替代）


# ============================================================================
# 压缩核心流程
# ============================================================================

def compress_file(input_path: str, output_path: str) -> None:
    """
    压缩文件。

    流程:
      1. 读取整个文件
      2. 基于熵变化自适应切分为变长块 (chunk_by_entropy)
      3. 对每块: 计算 H1/H2 → 决策策略 → 编码
      4. 打包为 LOC-COMP 格式
      5. 写入输出文件

    参数:
        input_path: 原始文件路径
        output_path: 压缩后输出路径
    """
    # 读取原始文件
    with open(input_path, "rb") as f:
        original_data = f.read()

    file_size = len(original_data)
    print(f"[压缩] 读取文件: {input_path} ({file_size} 字节)", file=sys.stderr)

    # 熵变自适应分块
    chunks = chunk_by_entropy(original_data)
    print(f"[分块] {file_size}B → {len(chunks)} 个变长块", file=sys.stderr)

    # 逐块处理
    blocks_data = []
    total_compressed_size = 0
    strategy_names = {RLE: "RLE", DPCM_HUF: "DPCM+HUF", SKIP: "SKIP", HUFFMAN_ONLY: "Huffman", BWT_HUF: "BWT+Huffman"}

    for i, block in enumerate(chunks):
        original_len = len(block)

        # 步骤 1: 计算熵
        h1 = calculate_h1(block)
        h2 = calculate_h2(block)

        # 步骤 2: 决策策略
        strategy = decide_strategy(h1, h2)

        # 步骤 3: 编码
        if strategy == SKIP:
            compressed = block
        elif strategy == RLE:
            compressed = rle_encode(block)
        elif strategy == DPCM_HUF:
            dpcm_data = dpcm_encode(block)
            compressed = huffman_encode(dpcm_data)
        else:  # BWT_HUF
            strategy = BWT_HUF
            compressed = huffman_encode(mtf_encode(bwt_encode(block)))

        ratio = len(compressed) / original_len if original_len > 0 else 0
        print(
            f"  块 {i}: {original_len}B | H1={h1} H2={h2} | "
            f"策略={strategy_names[strategy]} | 压缩后={len(compressed)}B ({ratio:.1%})",
            file=sys.stderr,
        )

        blocks_data.append({
            "original_len": original_len,
            "strategy": strategy,
            "h1": h1,
            "compressed_data": compressed,
        })
        total_compressed_size += len(compressed)

    # 步骤 4: 打包
    packed = pack_blocks(blocks_data)

    # 步骤 5: 写入
    with open(output_path, "wb") as f:
        f.write(packed)

    overall_ratio = total_compressed_size / file_size if file_size > 0 else 0
    print(
        f"[压缩完成] {file_size}B → {total_compressed_size}B "
        f"(压缩率 {overall_ratio:.1%}), 共 {len(chunks)} 块",
        file=sys.stderr,
    )


# ============================================================================
# 解压核心流程
# ============================================================================

def decompress_file(input_path: str, output_path: str) -> None:
    """
    解压 LOC-COMP 文件。

    流程:
      1. 读取压缩包
      2. 解包（自动识别策略并解码）
      3. 写入输出文件
      4. 输出还原后文件大小

    参数:
        input_path: LOC-COMP 压缩文件路径
        output_path: 解压后输出路径
    """
    # 读取压缩包
    with open(input_path, "rb") as f:
        packed_data = f.read()

    print(f"[解压] 读取压缩包: {input_path} ({len(packed_data)} 字节)", file=sys.stderr)

    # 解包
    unpack_to_file(packed_data, output_path)

    # 输出还原后文件大小
    restored_size = os.path.getsize(output_path)
    print(f"[解压完成] 已还原 {restored_size} 字节 → {output_path}", file=sys.stderr)


# ============================================================================
# 验证工具
# ============================================================================

def verify_files(original_path: str, restored_path: str) -> bool:
    """
    对比原始文件与还原文件，验证无损压缩。

    参数:
        original_path: 原始文件路径
        restored_path: 还原后文件路径

    返回:
        bool: 文件内容一致返回 True，否则 False
    """
    with open(original_path, "rb") as f:
        original = f.read()
    with open(restored_path, "rb") as f:
        restored = f.read()

    if len(original) != len(restored):
        print(f"[验证失败] 文件大小不一致: {len(original)} vs {len(restored)}", file=sys.stderr)
        return False

    if original != restored:
        # 找到第一个差异位置
        for i, (a, b) in enumerate(zip(original, restored)):
            if a != b:
                print(f"[验证失败] 字节 {i} 处不一致: {a:#04x} vs {b:#04x}", file=sys.stderr)
                return False

    md5_orig = hashlib.md5(original).hexdigest()
    md5_rest = hashlib.md5(restored).hexdigest()
    print(f"[验证通过] MD5: {md5_orig} (原始) = {md5_rest} (还原)", file=sys.stderr)
    return True


# ============================================================================
# CLI 入口
# ============================================================================

def print_usage():
    """打印使用说明。"""
    print("LOC-COMP — 高阶熵引导的自适应分块压缩器", file=sys.stderr)
    print(file=sys.stderr)
    print("用法:", file=sys.stderr)
    print("  python main.py compress   <输入文件> <输出文件>", file=sys.stderr)
    print("  python main.py decompress <输入文件> <输出文件>", file=sys.stderr)
    print("  python main.py verify     <原始文件> <还原文件>", file=sys.stderr)
    print(file=sys.stderr)
    print("示例:", file=sys.stderr)
    print("  python main.py compress data.txt data.txt.loc", file=sys.stderr)
    print("  python main.py decompress data.txt.loc restored.txt", file=sys.stderr)
    print("  python main.py verify data.txt restored.txt", file=sys.stderr)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print_usage()
        sys.exit(1)

    command = sys.argv[1].lower()

    if command == "compress":
        if len(sys.argv) != 4:
            print("错误: compress 需要 <输入文件> <输出文件> 两个参数", file=sys.stderr)
            print_usage()
            sys.exit(1)
        input_file = sys.argv[2]
        output_file = sys.argv[3]
        if not os.path.exists(input_file):
            print(f"错误: 输入文件不存在: {input_file}", file=sys.stderr)
            sys.exit(1)
        compress_file(input_file, output_file)

    elif command == "decompress":
        if len(sys.argv) != 4:
            print("错误: decompress 需要 <输入文件> <输出文件> 两个参数", file=sys.stderr)
            print_usage()
            sys.exit(1)
        input_file = sys.argv[2]
        output_file = sys.argv[3]
        if not os.path.exists(input_file):
            print(f"错误: 输入文件不存在: {input_file}", file=sys.stderr)
            sys.exit(1)
        decompress_file(input_file, output_file)

    elif command == "verify":
        if len(sys.argv) != 4:
            print("错误: verify 需要 <原始文件> <还原文件> 两个参数", file=sys.stderr)
            print_usage()
            sys.exit(1)
        verify_files(sys.argv[2], sys.argv[3])

    else:
        print(f"错误: 未知命令 '{command}'", file=sys.stderr)
        print_usage()
        sys.exit(1)
