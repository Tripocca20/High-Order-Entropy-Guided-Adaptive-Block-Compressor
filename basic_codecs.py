#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
模块 B：基础压缩算法库 (basic_codecs.py)
=========================================
实现三种基础编解码器，每种都包含编码和解码函数：
  1. RLE (游程编码): rle_encode / rle_decode
  2. DPCM (差分脉冲编码调制): dpcm_encode / dpcm_decode
  3. Huffman (霍夫曼编码): huffman_encode / huffman_decode

霍夫曼编码采用规范霍夫曼码 (Canonical Huffman)，头部格式：
  [符号数: 2B uint16] [原始数据长度: 4B uint32]
  [符号1: 1B][码长1: 1B] ... [符号N: 1B][码长N: 1B]
  [比特流: 变长，高位在前(MSB-first)打包]
"""

import heapq
import struct
from collections import Counter


# ============================================================================
# 算法 1: RLE 游程编码
# ============================================================================

def rle_encode(data: bytes) -> bytes:
    """
    标准游程编码。
    格式: [重复次数(1B)][字节值(1B)] 对，最大重复计数255。
    超过255的连续重复将拆分为多个块。

    参数:
        data: 原始字节数据

    返回:
        bytes: RLE编码后的数据
    """
    if not data:
        return b""

    result = bytearray()
    i = 0
    n = len(data)

    while i < n:
        byte_val = data[i]
        count = 1
        # 向后扫描连续相同字节，上限255
        while i + count < n and data[i + count] == byte_val and count < 255:
            count += 1
        result.append(count)
        result.append(byte_val)
        i += count

    return bytes(result)


def rle_decode(data: bytes) -> bytes:
    """
    RLE解码——编码的逆过程。

    参数:
        data: RLE编码后的数据

    返回:
        bytes: 解码还原的原始数据
    """
    if not data:
        return b""

    result = bytearray()
    for i in range(0, len(data), 2):
        count = data[i]
        byte_val = data[i + 1]
        result.extend([byte_val] * count)

    return bytes(result)


# ============================================================================
# 算法 2: DPCM 差分编码
# ============================================================================

def dpcm_encode(data: bytes) -> bytes:
    """
    DPCM（差分脉冲编码调制）编码。
    首字节原样保留，后续每个字节存储与前一字节的差值（模256）。

    dpcm[i] = (data[i] - data[i-1]) & 0xFF,  i >= 1
    dpcm[0] = data[0]

    参数:
        data: 原始字节数据

    返回:
        bytes: DPCM编码后的数据（长度与输入相同）
    """
    if not data:
        return b""

    result = bytearray()
    result.append(data[0])

    for i in range(1, len(data)):
        delta = (data[i] - data[i - 1]) & 0xFF
        result.append(delta)

    return bytes(result)


def dpcm_decode(data: bytes) -> bytes:
    """
    DPCM解码——编码的逆过程。

    original[0] = data[0]
    original[i] = (original[i-1] + data[i]) & 0xFF,  i >= 1

    参数:
        data: DPCM编码后的数据

    返回:
        bytes: 解码还原的原始数据
    """
    if not data:
        return b""

    result = bytearray()
    result.append(data[0])

    for i in range(1, len(data)):
        original = (result[i - 1] + data[i]) & 0xFF
        result.append(original)

    return bytes(result)


# ============================================================================
# 算法 3: Huffman 霍夫曼编码（规范霍夫曼码）
# ============================================================================

class _HuffmanNode:
    """霍夫曼树节点（内部使用）"""
    __slots__ = ("symbol", "freq", "left", "right")

    def __init__(self, freq=0, symbol=None, left=None, right=None):
        self.symbol = symbol
        self.freq = freq
        self.left = left
        self.right = right

    def __lt__(self, other):
        return self.freq < other.freq


def _build_code_lengths(root, depth=0, lengths=None):
    """遍历霍夫曼树，收集每个符号的码长。"""
    if lengths is None:
        lengths = {}
    if root.symbol is not None:
        lengths[root.symbol] = depth
    else:
        if root.left:
            _build_code_lengths(root.left, depth + 1, lengths)
        if root.right:
            _build_code_lengths(root.right, depth + 1, lengths)
    return lengths


def _generate_canonical_codes(lengths):
    """
    由码长生成规范霍夫曼码。

    规范码规则:
    - 按 (码长, 符号值) 升序排列
    - 第一个码为全0
    - 后续：若码长相同则 code += 1；若码长变长则 code = (code + 1) << (new_len - old_len)
    """
    # 按码长、符号排序
    sorted_symbols = sorted(lengths.items(), key=lambda x: (x[1], x[0]))

    code_table = {}   # symbol -> (code_int, code_length)
    decode_table = {} # (code_int, code_length) -> symbol

    code = 0
    prev_len = 0

    for symbol, length in sorted_symbols:
        if length > prev_len:
            code <<= (length - prev_len)
            prev_len = length
        code_table[symbol] = (code, length)
        decode_table[(code, length)] = symbol
        code += 1

    return code_table, decode_table


def huffman_encode(data: bytes) -> bytes:
    """
    规范霍夫曼编码。

    头部格式:
      [符号数: 2B, uint16, big-endian]
      [原始数据长度: 4B, uint32, big-endian]
      [符号1: 1B][码长1: 1B] ... [符号N: 1B][码长N: 1B]  (按码长、符号排序)
      [比特流: 变长，高位在前(MSB-first)打包，末尾补0至整字节]

    参数:
        data: 原始字节数据

    返回:
        bytes: 完整霍夫曼编码（头部+比特流）
    """
    if not data:
        # 空数据：符号数=0，原始长度=0，无符号表，无比特流
        return struct.pack(">HI", 0, 0)

    freq = Counter(data)

    # 构建霍夫曼树
    heap = [_HuffmanNode(freq=f, symbol=s) for s, f in freq.items()]
    heapq.heapify(heap)

    while len(heap) > 1:
        left = heapq.heappop(heap)
        right = heapq.heappop(heap)
        parent = _HuffmanNode(freq=left.freq + right.freq, left=left, right=right)
        heapq.heappush(heap, parent)

    root = heap[0]

    # 特殊情况：只有一种符号
    if root.symbol is not None:
        lengths = {root.symbol: 1}  # 码长为1（用0表示）
    else:
        lengths = _build_code_lengths(root)

    # 生成规范码
    code_table, _ = _generate_canonical_codes(lengths)

    # 构建头部
    header = bytearray()
    header.extend(struct.pack(">H", len(lengths)))       # 符号数
    header.extend(struct.pack(">I", len(data)))           # 原始数据长度

    # 按 (码长, 符号) 排序写入符号表
    sorted_entries = sorted(lengths.items(), key=lambda x: (x[1], x[0]))
    for symbol, length in sorted_entries:
        header.append(symbol)
        header.append(length)

    # 构建比特流（高位在前）
    bit_buffer = 0
    bit_count = 0
    body = bytearray()

    for byte_val in data:
        code_int, code_len = code_table[byte_val]
        # 将 code_int 的 code_len 位逐位推入缓冲区（MSB优先）
        for shift in range(code_len - 1, -1, -1):
            bit = (code_int >> shift) & 1
            bit_buffer = (bit_buffer << 1) | bit
            bit_count += 1
            if bit_count == 8:
                body.append(bit_buffer)
                bit_buffer = 0
                bit_count = 0

    # 末尾补齐
    if bit_count > 0:
        bit_buffer <<= (8 - bit_count)
        body.append(bit_buffer)

    return bytes(header) + bytes(body)


def huffman_decode(encoded_data: bytes) -> bytes:
    """
    规范霍夫曼解码——huffman_encode 的逆过程。

    参数:
        encoded_data: huffman_encode 产生的完整编码数据

    返回:
        bytes: 解码还原的原始数据
    """
    if not encoded_data:
        return b""

    pos = 0

    # 读取头部
    num_symbols = struct.unpack(">H", encoded_data[pos:pos + 2])[0]
    pos += 2
    original_length = struct.unpack(">I", encoded_data[pos:pos + 4])[0]
    pos += 4

    if num_symbols == 0:
        return b""

    # 读取符号表
    lengths = {}
    for _ in range(num_symbols):
        symbol = encoded_data[pos]
        code_len = encoded_data[pos + 1]
        lengths[symbol] = code_len
        pos += 2

    # 重建规范码解码表
    _, decode_table = _generate_canonical_codes(lengths)

    # 解码比特流
    body = encoded_data[pos:]
    result = bytearray()

    current_code = 0
    current_len = 0

    for byte_val in body:
        for shift in range(7, -1, -1):  # MSB优先
            bit = (byte_val >> shift) & 1
            current_code = (current_code << 1) | bit
            current_len += 1

            key = (current_code, current_len)
            if key in decode_table:
                result.append(decode_table[key])
                current_code = 0
                current_len = 0
                if len(result) >= original_length:
                    return bytes(result)

    return bytes(result)


# ============================================================================
# 算法 4: BWT + MTF 变换（Burrows-Wheeler + Move-to-Front）
# ============================================================================

def bwt_encode(data: bytes) -> bytes:
    """
    Burrows-Wheeler 变换。对所有循环移位做字典序排序，取最后一列。

    使用 cmp_to_key 惰性比较：逐字节比，不创建旋转串副本。
    内存从 O(n²) 降为 O(n)——8192B 块仅需 ~64KB（索引数组），
    而非 sort(key=…) 的 67MB（全部旋转串缓存）。
    输出: [原始行索引 4B uint32] + [最后一列]
    """
    n = len(data)
    if n == 0:
        return struct.pack(">I", 0)

    # 惰性比较：逐字节对比两个旋转位置，不创建副本
    def _cmp_rot(i: int, j: int) -> int:
        for k in range(n):
            a = data[(i + k) % n]
            b = data[(j + k) % n]
            if a != b:
                return -1 if a < b else 1
        return 0

    from functools import cmp_to_key
    indices = list(range(n))
    indices.sort(key=cmp_to_key(_cmp_rot))
    original_idx = indices.index(0)
    last_column = bytes(data[(i - 1) % n] for i in indices)
    return struct.pack(">I", original_idx) + last_column


def bwt_decode(data: bytes) -> bytes:
    """逆 BWT——通过 LF-mapping 从最后一列和行索引重建原始数据。"""
    if len(data) < 4:
        return b""
    original_idx = struct.unpack(">I", data[:4])[0]
    L = data[4:]
    n = len(L)
    if n == 0:
        return b""

    F = sorted(L)
    l_positions = [[] for _ in range(256)]
    for i, b in enumerate(L):
        l_positions[b].append(i)

    counters = [0] * 256
    next_arr = [0] * n
    for i in range(n):
        b = F[i]
        next_arr[i] = l_positions[b][counters[b]]
        counters[b] += 1

    result = bytearray(n)
    p = original_idx
    for i in range(n):
        result[i] = F[p]
        p = next_arr[p]
    return bytes(result)


def mtf_encode(data: bytes) -> bytes:
    """
    Move-to-Front 变换。维护 0..255 符号表，每字节输出其位置并移到最前。
    BWT 聚拢的相同字符 → MTF 输出大量连续的 0,1,2 等小值。
    """
    alphabet = list(range(256))
    result = bytearray()
    for b in data:
        pos = alphabet.index(b)
        result.append(pos)
        alphabet.pop(pos)
        alphabet.insert(0, b)
    return bytes(result)


def mtf_decode(data: bytes) -> bytes:
    """逆 MTF——还原 Move-to-Front 变换。"""
    alphabet = list(range(256))
    result = bytearray()
    for pos in data:
        b = alphabet[pos]
        result.append(b)
        alphabet.pop(pos)
        alphabet.insert(0, b)
    return bytes(result)

