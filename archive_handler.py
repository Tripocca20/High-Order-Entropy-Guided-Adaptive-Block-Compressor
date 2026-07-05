#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
模块 D：文件打包/解包器 (archive_handler.py)
=============================================
定义 LOC-COMP 二进制压缩文件格式，并实现打包与解包功能。

文件格式规范（大端字节序 / Big-Endian）:
┌──────────────────────────────────────────────────┐
│  魔数 Magic:  3 bytes  (0x4C 0x4F 0x43 = "LOC") │
│  版本 Version: 1 byte  (0x01)                     │
│  总块数 Count: 4 bytes  (uint32)                  │
├──────────────────────────────────────────────────┤
│  对于每个块 (重复 Count 次):                      │
│    原始长度:       4 bytes (uint32)               │
│    策略ID:         1 byte  (uint8)                │
│    原始H1值:       4 bytes (float32)              │
│    压缩后数据长度: 4 bytes (uint32)               │
│    压缩后数据:     变长 bytes                     │
└──────────────────────────────────────────────────┘
"""

import struct
from basic_codecs import rle_decode, dpcm_decode, huffman_decode, mtf_decode, bwt_decode

# 文件格式常量
MAGIC = b"\x4C\x4F\x43"  # "LOC"
VERSION = 0x01

# 策略代号（与 decision_engine 保持一致）
RLE = 0
DPCM_HUF = 1
SKIP = 2
HUFFMAN_ONLY = 3
BWT_HUF = 4


def pack_blocks(blocks_data: list) -> bytes:
    """
    将压缩后的块数据打包为 LOC-COMP 二进制格式。

    参数:
        blocks_data: 列表，每个元素为 dict:
            {
                "original_len": int,     # 块原始字节数
                "strategy": int,         # 策略代号 (0=RLE, 1=DPCM_HUF, 2=SKIP)
                "h1": float,             # 块原始一阶熵
                "compressed_data": bytes # 压缩后的数据
            }

    返回:
        bytes: 完整的 LOC-COMP 打包数据
    """
    result = bytearray()

    # 写入文件头
    result.extend(MAGIC)                        # 魔数 3B
    result.append(VERSION)                      # 版本 1B
    result.extend(struct.pack(">I", len(blocks_data)))  # 总块数 4B

    # 写入每个块
    for block in blocks_data:
        original_len = block["original_len"]
        strategy = block["strategy"]
        h1 = block["h1"]
        compressed_data = block["compressed_data"]

        result.extend(struct.pack(">I", original_len))   # 原始长度 4B
        result.append(strategy)                          # 策略ID 1B
        result.extend(struct.pack(">f", h1))             # 原始H1值 4B
        result.extend(struct.pack(">I", len(compressed_data)))  # 压缩后长度 4B
        result.extend(compressed_data)                   # 压缩数据 变长

    return bytes(result)


def unpack_to_bytes(packed_data: bytes) -> bytes:
    """
    解包 LOC-COMP 格式数据，将每个块按策略解码后拼接为原始数据。

    参数:
        packed_data: LOC-COMP 格式的完整打包数据

    返回:
        bytes: 解码还原的原始文件数据

    异常:
        ValueError: 魔数不匹配或版本不支持
    """
    if not packed_data:
        return b""

    pos = 0

    # 读取文件头
    magic = packed_data[pos:pos + 3]
    pos += 3
    if magic != MAGIC:
        raise ValueError(f"无效的 LOC-COMP 文件：魔数不匹配 (期望 {MAGIC.hex()}, 实际 {magic.hex()})")

    version = packed_data[pos]
    pos += 1
    if version != VERSION:
        raise ValueError(f"不支持的版本号: {version} (当前支持版本 {VERSION})")

    block_count = struct.unpack(">I", packed_data[pos:pos + 4])[0]
    pos += 4

    result = bytearray()

    for _ in range(block_count):
        # 读取块头
        original_len = struct.unpack(">I", packed_data[pos:pos + 4])[0]
        pos += 4

        strategy = packed_data[pos]
        pos += 1

        # h1 在这里仅用于记录，解压时不需要
        _h1 = struct.unpack(">f", packed_data[pos:pos + 4])[0]
        pos += 4

        compressed_len = struct.unpack(">I", packed_data[pos:pos + 4])[0]
        pos += 4

        # 读取压缩数据
        compressed_data = packed_data[pos:pos + compressed_len]
        pos += compressed_len

        # 根据策略解码
        if strategy == SKIP:
            # 不压缩，直接使用原始数据
            decoded = compressed_data

        elif strategy == RLE:
            decoded = rle_decode(compressed_data)

        elif strategy == DPCM_HUF:
            # DPCM_HUF: 先霍夫曼解码，再DPCM解码
            dpcm_data = huffman_decode(compressed_data)
            decoded = dpcm_decode(dpcm_data)

        elif strategy == HUFFMAN_ONLY:
            # 纯霍夫曼：直接霍夫曼解码
            decoded = huffman_decode(compressed_data)

        elif strategy == BWT_HUF:
            # BWT_HUF: 霍夫曼解码 → 逆MTF → 逆BWT
            mtf_data = huffman_decode(compressed_data)
            bwt_data = mtf_decode(mtf_data)
            decoded = bwt_decode(bwt_data)

        else:
            raise ValueError(f"未知策略代号: {strategy}")

        # 验证解码长度
        if len(decoded) != original_len:
            raise ValueError(
                f"块解码长度不匹配: 期望 {original_len} 字节, 实际 {len(decoded)} 字节"
            )

        result.extend(decoded)

    return bytes(result)


def unpack_to_file(packed_data: bytes, output_path: str) -> None:
    """
    解包 LOC-COMP 格式数据并写入文件。

    参数:
        packed_data: LOC-COMP 格式的完整打包数据
        output_path: 输出文件路径
    """
    original_data = unpack_to_bytes(packed_data)
    with open(output_path, "wb") as f:
        f.write(original_data)
