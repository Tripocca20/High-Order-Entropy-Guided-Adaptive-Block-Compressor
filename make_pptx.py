#!/usr/bin/env python3
"""生成专业答辩 PPT"""

from pptx import Presentation
from pptx.util import Inches, Pt, Emu, Cm
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
import os

# ═══════════════════════════════════════════
# 配色方案
# ═══════════════════════════════════════════
PRIMARY   = RGBColor(0x15, 0x65, 0xC0)   # 深蓝主色
ACCENT    = RGBColor(0x1E, 0x88, 0xE5)   # 亮蓝强调
DARK_BG   = RGBColor(0x0D, 0x2B, 0x4E)   # 深色背景
WHITE     = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT     = RGBColor(0xF5, 0xF8, 0xFC)   # 浅背景
TEXT_DARK  = RGBColor(0x1A, 0x1A, 0x2E)
TEXT_GRAY  = RGBColor(0x5A, 0x6A, 0x7A)
TEXT_LIGHT = RGBColor(0xA0, 0xB8, 0xD0)
RED_ACC    = RGBColor(0xE5, 0x39, 0x35)
GREEN_ACC  = RGBColor(0x2E, 0x7D, 0x32)
ORANGE_ACC = RGBColor(0xEF, 0x6C, 0x00)
CARD_BG    = RGBColor(0xFF, 0xFF, 0xFF)
BORDER     = RGBColor(0xE0, 0xE8, 0xF0)

BASE = os.path.dirname(os.path.abspath(__file__))
prs = Presentation()
prs.slide_width  = Inches(13.333)
prs.slide_height = Inches(7.5)
W, H = prs.slide_width, prs.slide_height


def rgb_hex(r, g, b):
    return RGBColor(r, g, b)


# ═══════════════════════════════════════════
# 基础组件
# ═══════════════════════════════════════════
def add_slide(bg_color=LIGHT):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.background
    bg.fill.solid()
    bg.fill.fore_color.rgb = bg_color
    return slide


def add_rect(slide, l, t, w, h, fill=None, border=None, radius=None):
    shape = slide.shapes.add_shape(1, l, t, w, h)
    shape.line.fill.background()
    if fill:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill
    else:
        shape.fill.background()
    if border:
        shape.line.color.rgb = border
        shape.line.width = Pt(0.8)
    return shape


def add_rounded_rect(slide, l, t, w, h, fill=CARD_BG, border=BORDER):
    shape = slide.shapes.add_shape(
        5, l, t, w, h)  # rounded rectangle
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if border:
        shape.line.color.rgb = border
        shape.line.width = Pt(0.5)
    else:
        shape.line.fill.background()
    return shape


def add_text(slide, l, t, w, h, text, size=16, bold=False,
             color=TEXT_DARK, align=PP_ALIGN.LEFT, font='Microsoft YaHei'):
    txBox = slide.shapes.add_textbox(l, t, w, h)
    tf = txBox.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(size)
    p.font.bold = bold
    p.font.color.rgb = color
    p.alignment = align
    p.font.name = font
    return txBox


def add_rich_text(slide, l, t, w, h, segments, align=PP_ALIGN.LEFT):
    """segments: list of (text, size, bold, color)"""
    txBox = slide.shapes.add_textbox(l, t, w, h)
    tf = txBox.text_frame
    tf.word_wrap = True
    for i, seg in enumerate(segments):
        if i == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        text, size, bold, color = seg
        p.text = text
        p.font.size = Pt(size)
        p.font.bold = bold
        p.font.color.rgb = color
        p.alignment = align
        p.space_after = Pt(2)
    return txBox


def add_bullets(slide, l, t, w, h, items, size=15, color=TEXT_DARK, spacing=6):
    txBox = slide.shapes.add_textbox(l, t, w, h)
    tf = txBox.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = item
        p.font.size = Pt(size)
        p.font.color.rgb = color
        p.space_after = Pt(spacing)
    return txBox


def title_bar(slide, text, subtitle=None):
    """Standard slide title bar"""
    add_rect(slide, Inches(0), Inches(0), W, Inches(1.15), PRIMARY)
    # accent line
    add_rect(slide, Inches(0), Inches(1.15), W, Inches(0.04), ACCENT)
    add_text(slide, Inches(0.8), Inches(0.2), Inches(11), Inches(0.6),
             text, size=28, bold=True, color=WHITE)
    if subtitle:
        add_text(slide, Inches(0.8), Inches(0.7), Inches(11), Inches(0.35),
                 subtitle, size=14, color=TEXT_LIGHT)


def slide_number(slide, num, total=20):
    add_text(slide, Inches(12.2), Inches(7.1), Inches(1), Inches(0.3),
             f"{num}/{total}", size=10, color=TEXT_LIGHT, align=PP_ALIGN.RIGHT)


def info_card(slide, l, t, w, h, title, items, title_color=PRIMARY):
    """A card with title and bullet items"""
    add_rounded_rect(slide, l, t, w, h, CARD_BG, BORDER)
    add_rect(slide, l + Inches(0.05), t + Inches(0.15), Inches(0.08), Inches(0.35), title_color)
    add_text(slide, l + Inches(0.3), t + Inches(0.12), w - Inches(0.5), Inches(0.4),
             title, size=18, bold=True, color=title_color)
    add_bullets(slide, l + Inches(0.3), t + Inches(0.55), w - Inches(0.6), h - Inches(0.7),
                items, size=13, color=TEXT_DARK)


def mini_table(slide, l, t, w, rows, col_widths, header=True):
    """Simple table with rows of (values, is_header_bg)"""
    rh = Inches(0.38)
    for ri, (vals, bg) in enumerate(rows):
        y = t + ri * rh
        if bg:
            add_rect(slide, l, y, w, rh, bg)
        else:
            add_rect(slide, l, y, w, rh, None)
        x = l
        for vi, val in enumerate(vals):
            cw = col_widths[vi] if vi < len(col_widths) else Inches(2)
            bold = ri == 0 and header
            clr = WHITE if bg == PRIMARY else TEXT_DARK
            add_text(slide, x + Inches(0.1), y + Inches(0.04), cw - Inches(0.15), Inches(0.3),
                     str(val), size=11, bold=bold, color=clr)
            x += cw


# ═══════════════════════════════════════════
# 封面 (Slide 1)
# ═══════════════════════════════════════════
slide = add_slide(DARK_BG)
# decorative shapes
add_rect(slide, Inches(0), Inches(0), W, Inches(0.08), ACCENT)
add_rect(slide, Inches(0), Inches(7.42), W, Inches(0.08), ACCENT)
# large circle decoration
circle = slide.shapes.add_shape(9, Inches(9.5), Inches(-1.5), Inches(6), Inches(6))  # oval
circle.fill.background()
circle.line.color.rgb = rgb_hex(0x1A, 0x40, 0x70)
circle.line.width = Pt(2)

add_text(slide, Inches(1.2), Inches(1.2), Inches(11), Inches(1.2),
         "LOC-COMP", size=56, bold=True, color=WHITE)
add_text(slide, Inches(1.2), Inches(2.4), Inches(11), Inches(0.8),
         "高阶熵引导的自适应分块压缩器", size=34, bold=True, color=ACCENT)
add_rect(slide, Inches(1.2), Inches(3.3), Inches(3), Inches(0.04), ACCENT)
add_text(slide, Inches(1.2), Inches(3.6), Inches(11), Inches(0.6),
         "基于一阶/二阶熵联合判决的无损压缩系统", size=20, color=TEXT_LIGHT)
add_text(slide, Inches(1.2), Inches(5.5), Inches(5), Inches(0.5),
         "信息论课程大作业", size=22, bold=True, color=WHITE)
add_text(slide, Inches(1.2), Inches(6.1), Inches(5), Inches(0.4),
         "洪晔天    刘子涵    王满    潘昱成", size=18, color=TEXT_LIGHT)

# ═══════════════════════════════════════════
# 目录 (Slide 2)
# ═══════════════════════════════════════════
slide = add_slide(WHITE)
title_bar(slide, "目  录")
sections = [
    ("01", "背景与动机", "通用压缩器的困境与本项目出发点"),
    ("02", "理论基础", "H1/H2 定义与策略路由的熵空间"),
    ("03", "系统设计", "熵变分块 + 四策略编码架构"),
    ("04", "实验设计", "8 数据集 × 5 方案"),
    ("05", "实验结果", "压缩率 / 时间 / 内存分析"),
    ("06", "讨论与总结", "局限、创新点与未来方向"),
]
y = 1.8
for i, (num, title, desc) in enumerate(sections):
    bg_color = LIGHT if i % 2 == 0 else WHITE
    add_rounded_rect(slide, Inches(1.5), Inches(y), Inches(10), Inches(0.75), bg_color, None)
    add_text(slide, Inches(1.8), Inches(y + 0.12), Inches(0.6), Inches(0.5),
             num, size=24, bold=True, color=ACCENT)
    add_text(slide, Inches(2.5), Inches(y + 0.08), Inches(3), Inches(0.35),
             title, size=20, bold=True, color=TEXT_DARK)
    add_text(slide, Inches(2.5), Inches(y + 0.42), Inches(8), Inches(0.3),
             desc, size=12, color=TEXT_GRAY)
    y += 0.85
slide_number(slide, 2)

# ═══════════════════════════════════════════
# 3. 背景
# ═══════════════════════════════════════════
slide = add_slide(WHITE)
title_bar(slide, "通用压缩器的困境", "背景与动机")
add_text(slide, Inches(0.8), Inches(1.6), Inches(11), Inches(0.5),
         "核心问题：单一算法无法适配所有数据类型的信源特征",
         size=20, bold=True, color=TEXT_DARK)
# Two comparison cards
for ci, (name, logo_color) in enumerate([("zlib (LZ77 + Huffman)", GREEN_ACC), ("bzip2 (BWT + Huffman)", ORANGE_ACC)]):
    x = Inches(0.8 + ci * 6.2)
    add_rounded_rect(slide, x, Inches(2.3), Inches(5.8), Inches(2.8), CARD_BG, BORDER)
    add_rect(slide, x + Inches(0.15), Inches(2.45), Inches(0.08), Inches(0.35), logo_color)
    add_text(slide, x + Inches(0.4), Inches(2.4), Inches(5), Inches(0.4),
             name, size=18, bold=True, color=logo_color)
    if ci == 0:
        rows = [("英文文本", "28.6%", "✓ 优秀"), ("正弦信号", "99.4%", "✗ 几乎无效")]
    else:
        rows = [("英文文本", "21.1%", "✓ 优秀"), ("正弦信号", "80.7%", "△ 一般")]
    for ri, (dtype, ratio, verdict) in enumerate(rows):
        y = Inches(2.95 + ri * 0.45)
        clr = GREEN_ACC if "✓" in verdict else RED_ACC if "✗" in verdict else ORANGE_ACC
        add_text(slide, x + Inches(0.4), y, Inches(1.8), Inches(0.35), dtype, size=14, color=TEXT_DARK)
        add_text(slide, x + Inches(2.4), y, Inches(1.2), Inches(0.35), ratio, size=16, bold=True, color=TEXT_DARK)
        add_text(slide, x + Inches(3.8), y, Inches(2), Inches(0.35), verdict, size=14, color=clr)

add_text(slide, Inches(0.8), Inches(5.6), Inches(11), Inches(0.6),
         "➜  能否在压缩前根据数据特征选择最优策略？",
         size=24, bold=True, color=PRIMARY, align=PP_ALIGN.CENTER)
slide_number(slide, 3)

# ═══════════════════════════════════════════
# 4. 核心思想
# ═══════════════════════════════════════════
slide = add_slide(WHITE)
title_bar(slide, "核心思想", "理论基础")
add_rounded_rect(slide, Inches(0.8), Inches(1.8), Inches(11.5), Inches(1.6), CARD_BG, BORDER)
add_text(slide, Inches(1.2), Inches(2.0), Inches(10.5), Inches(0.5),
         "假设：信源的熵指标（H1、H2）可以在压缩前判别其最优策略",
         size=22, bold=True, color=PRIMARY, align=PP_ALIGN.CENTER)
add_text(slide, Inches(1.2), Inches(2.7), Inches(10.5), Inches(0.5),
         "原始数据   ➜   计算 H1 / H2   ➜   策略判决   ➜   编码",
         size=24, bold=True, color=ACCENT, align=PP_ALIGN.CENTER)
# Three columns
for ci, (icon, title, desc) in enumerate([
        ("H₁", "一阶熵", "字节频率分布\n判断\"是否可压\""),
        ("H₂", "二阶条件熵", "相邻字节依赖\n判断\"如何压\""),
        ("→", "策略路由", "H1/H2 组合\n→ 最优算法"),
]):
    x = Inches(1.0 + ci * 4)
    add_rounded_rect(slide, x, Inches(4.0), Inches(3.6), Inches(2.5), CARD_BG, BORDER)
    add_rect(slide, x + Inches(1.5), Inches(4.1), Inches(0.6), Inches(0.06), ACCENT)
    add_text(slide, x + Inches(0.3), Inches(4.4), Inches(3), Inches(0.5),
             icon, size=22, bold=True, color=PRIMARY, align=PP_ALIGN.CENTER)
    add_text(slide, x + Inches(0.3), Inches(4.9), Inches(3), Inches(0.4),
             title, size=16, bold=True, color=TEXT_DARK, align=PP_ALIGN.CENTER)
    add_text(slide, x + Inches(0.3), Inches(5.4), Inches(3), Inches(0.8),
             desc, size=14, color=TEXT_GRAY, align=PP_ALIGN.CENTER)
slide_number(slide, 4)

# ═══════════════════════════════════════════
# 5. H1/H2 定义
# ═══════════════════════════════════════════
slide = add_slide(WHITE)
title_bar(slide, "一阶熵与二阶条件熵", "理论基础")
add_rounded_rect(slide, Inches(0.8), Inches(1.6), Inches(11.5), Inches(1.8), CARD_BG, BORDER)
add_text(slide, Inches(1.2), Inches(1.7), Inches(10.5), Inches(0.5),
         "定义", size=16, bold=True, color=PRIMARY)
add_text(slide, Inches(1.2), Inches(2.2), Inches(10.5), Inches(0.5),
         "H₁(X) = -Σ p(b)·log₂ p(b)    [0, 8] bit       H₂(X) = H(Xi|Xi-₁) = H(Xi-₁,Xi) - H(Xi-₁)",
         size=18, bold=True, color=TEXT_DARK)
# Two side-by-side explanations
for ci, (ratio, meaning, examples) in enumerate([
        ("≈ 1.0", "无记忆信源", "随机数据 —— 已知前字节对预测无帮助"),
        ("≪ 1.0", "强马尔可夫性", "① 数值连续性（正弦波）→ DPCM 有效\n② 结构性约束（UTF-8中文）→ DPCM 无效"),
]):
    x = Inches(0.8 + ci * 6.2)
    add_rounded_rect(slide, x, Inches(3.8), Inches(5.8), Inches(1.4), CARD_BG, BORDER)
    add_text(slide, x + Inches(0.3), Inches(3.9), Inches(5), Inches(0.4),
             f"H₂/H₁ {ratio}", size=20, bold=True, color=PRIMARY)
    add_text(slide, x + Inches(0.3), Inches(4.3), Inches(5), Inches(0.3),
             meaning, size=16, bold=True, color=TEXT_DARK)
    add_text(slide, x + Inches(0.3), Inches(4.65), Inches(5), Inches(0.5),
             examples, size=13, color=TEXT_GRAY)

add_rounded_rect(slide, Inches(0.8), Inches(5.6), Inches(11.5), Inches(1.2), rgb_hex(0xFF, 0xF3, 0xE0), None)
add_text(slide, Inches(1.2), Inches(5.7), Inches(10.5), Inches(0.4),
         "⚠ 关键问题", size=16, bold=True, color=RED_ACC)
add_text(slide, Inches(1.2), Inches(6.1), Inches(10.5), Inches(0.5),
         "H₂/H₁ 比值无法区分两种机制 → 需要引入 H₁ 下限（>6.5）作为辅助判据",
         size=15, color=TEXT_DARK)
slide_number(slide, 5)

# ═══════════════════════════════════════════
# 6. 路由矩阵
# ═══════════════════════════════════════════
slide = add_slide(WHITE)
title_bar(slide, "策略路由矩阵", "全部决策基于熵，不编码两次选优")
routes = [
    ("H₁ < 1.5 或 H₂ < 0.1", "—", "RLE", "确定信源 / 长游程", GREEN_ACC),
    ("H₁ > 6.5", "H₂/H₁ < 0.6", "DPCM + Huffman", "高熵 + 数值连续", ACCENT),
    ("H₁ > 7.8", "H₂/H₁ > 0.6", "SKIP", "真随机", RED_ACC),
    ("其余", "其余", "BWT + Huffman", "中熵有结构数据（默认兜底）", ORANGE_ACC),
]
y = Inches(2.0)
col_x = [Inches(1.2), Inches(4.2), Inches(6.0), Inches(9.0), Inches(11.5)]
for h1c, h2c, strat, meaning, clr in routes:
    add_rounded_rect(slide, Inches(0.8), y, Inches(11.5), Inches(0.9), CARD_BG, BORDER)
    add_rect(slide, Inches(0.95), y + Inches(0.2), Inches(0.06), Inches(0.5), clr)
    add_text(slide, Inches(1.3), y + Inches(0.18), Inches(2.8), Inches(0.5),
             h1c, size=16, bold=True, color=TEXT_DARK)
    add_text(slide, Inches(4.3), y + Inches(0.18), Inches(1.6), Inches(0.5),
             h2c, size=16, bold=True, color=TEXT_DARK)
    add_text(slide, Inches(6.1), y + Inches(0.18), Inches(2.8), Inches(0.5),
             strat, size=17, bold=True, color=clr)
    add_text(slide, Inches(9.1), y + Inches(0.18), Inches(3.2), Inches(0.5),
             meaning, size=15, color=TEXT_GRAY)
    y += Inches(1.0)

add_text(slide, Inches(0.8), Inches(6.2), Inches(11), Inches(0.5),
         "RLE / DPCM / SKIP 覆盖极端情况；BWT 作为默认兜底——H₁/H₂ 在此区间天然无法进一步细分",
         size=14, color=TEXT_GRAY, align=PP_ALIGN.CENTER)
slide_number(slide, 6)

# ═══════════════════════════════════════════
# 7. 系统架构
# ═══════════════════════════════════════════
slide = add_slide(WHITE)
title_bar(slide, "系统架构总览", "系统设计")
# Flow bar
add_rounded_rect(slide, Inches(0.8), Inches(1.6), Inches(11.5), Inches(1.2), PRIMARY, None)
flow_text = "原始文件  ➜  熵变自适应分块  ➜  逐块 H1/H2  ➜  策略判决  ➜  编码  ➜  .loc 打包"
add_text(slide, Inches(1.2), Inches(1.85), Inches(11), Inches(0.5),
         flow_text, size=18, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
# Two columns
info_card(slide, Inches(0.8), Inches(3.2), Inches(5.5), Inches(3.5),
          "熵变自适应分块", [
              "① 双熵联合检测（H1 + H2）",
              "② EMA 基线平滑：B ← 0.3W + 0.7B",
              "③ 自适应 MIN_BLOCK：",
              "     max(128, min(n/20, 512))",
              "窗口 512B，步长 256B",
              "MAX_BLOCK = 8192B",
          ])
info_card(slide, Inches(7.0), Inches(3.2), Inches(5.5), Inches(3.5),
          "四种压缩策略", [
              "0. RLE — 游程编码",
              "1. DPCM + Huffman",
              "4. BWT + MTF + Huffman（默认）",
              "    BWT 惰性排序：内存 67MB→300KB",
              "2. SKIP — 原样存储",
              "文件格式：.loc（大端字节序）",
          ])
slide_number(slide, 7)

# ═══════════════════════════════════════════
# 8. 创新1: DPCM 下限
# ═══════════════════════════════════════════
slide = add_slide(WHITE)
title_bar(slide, "创新点 1：H1 下限排除 DPCM 误判", "系统设计")
for ci, (title, h1v, h2v, ratio, result, color) in enumerate([
        ("正弦波信号", "7.88", "3.98", "0.51 < 0.6 ✓", "DPCM 正确触发", GREEN_ACC),
        ("UTF-8 中文（《活着》）", "5.65", "2.92", "0.52 < 0.6 ✓", "走 BWT，不误触 DPCM", RED_ACC),
]):
    x = Inches(0.8 + ci * 6.2)
    add_rounded_rect(slide, x, Inches(1.8), Inches(5.8), Inches(3.0), CARD_BG, BORDER)
    add_rect(slide, x + Inches(0.15), Inches(1.95), Inches(0.08), Inches(0.35), color)
    add_text(slide, x + Inches(0.4), Inches(1.9), Inches(5), Inches(0.4),
             title, size=20, bold=True, color=color)
    add_text(slide, x + Inches(0.4), Inches(2.5), Inches(5), Inches(0.3),
             f"H₁ = {h1v}   H₂ = {h2v}   H₂/H₁ = {ratio}", size=14, color=TEXT_GRAY)
    if ci == 0:
        add_text(slide, x + Inches(0.4), Inches(3.0), Inches(5), Inches(0.3),
                 "H₁ > 6.5  ✓", size=18, bold=True, color=GREEN_ACC)
        add_text(slide, x + Inches(0.4), Inches(3.5), Inches(5), Inches(0.5),
                 "➜  DPCM 正确触发\n数值连续性 → 差分降熵", size=18, bold=True, color=GREEN_ACC)
    else:
        add_text(slide, x + Inches(0.4), Inches(3.0), Inches(5), Inches(0.3),
                 "H₁ < 6.5  ✗", size=18, bold=True, color=RED_ACC)
        add_text(slide, x + Inches(0.4), Inches(3.5), Inches(5), Inches(0.5),
                 "➜  走 BWT，不误触 DPCM\n字节结构约束 → 差分无效", size=18, bold=True, color=RED_ACC)

add_rounded_rect(slide, Inches(0.8), Inches(5.2), Inches(11.5), Inches(1.5), rgb_hex(0xE8, 0xF5, 0xE9), None)
add_text(slide, Inches(1.2), Inches(5.3), Inches(10.5), Inches(0.4),
         "关键设计：H₁ 下限 6.5 正确区分\"数值连续性\"与\"结构性约束\"",
         size=18, bold=True, color=TEXT_DARK, align=PP_ALIGN.CENTER)
add_text(slide, Inches(1.2), Inches(5.8), Inches(10.5), Inches(0.6),
         "两者 H₂/H₁ 均低，但物理机制完全不同。仅靠比值无法区分 → 引入 H₁ 下限。\n"
         "这是整个决策引擎中最精妙的一处设计。",
         size=14, color=TEXT_GRAY, align=PP_ALIGN.CENTER)
slide_number(slide, 8)

# ═══════════════════════════════════════════
# 9. 实验设计
# ═══════════════════════════════════════════
slide = add_slide(WHITE)
title_bar(slide, "实验设计", "8 数据集 × 5 方案，覆盖完整熵空间")
add_text(slide, Inches(0.8), Inches(1.5), Inches(11), Inches(0.4),
         "测试数据集", size=20, bold=True, color=PRIMARY)
data_rows = [
    (["1", "多值长重复", "85KB", "~1", "≈0", "20段不同值超长游程，验证H2辅助RLE(G6)", "RLE"], True),
    (["2", "英文圣经", "300KB", "4.51", "3.22", "自然语言高频词重复(God/Lord)，BWT理想场景", "BWT"], False),
    (["3", "中文《活着》", "304KB", "5.72", "3.47", "UTF-8编码，H2/H1=0.61，H1<6.5排除DPCM", "BWT"], True),
    (["4", "正弦+噪声", "100KB", "7.90", "5.94", "高斯噪声打破数值连续性，DPCM条件被关闭", "BWT"], False),
    (["5", "Lena图像", "65KB", "7.43", "4.92", "256×256灰度，7块DPCM+1块BWT", "DPCM/BWT"], True),
    (["6", "随机数据", "10KB", "7.98", "5.19", "真随机，触发SKIP", "SKIP"], False),
    (["7", "混合1", "100KB", "5.61", "3.70", "8KB文本+2KB随机交替，考验分块边界检测", "BWT+SKIP"], True),
    (["8", "混合2", "100KB", "4.52", "2.56", "4KB全零+4KB正弦交替，三策略协同", "RLE+BWT"], False),
]
col_w = [Inches(0.35), Inches(1.3), Inches(0.7), Inches(0.6), Inches(0.6), Inches(4.5), Inches(1.5)]
y = Inches(2.1)
for row, alt_bg in data_rows:
    bg_color = LIGHT if alt_bg else None
    add_rect(slide, Inches(0.8), y, Inches(11.5), Inches(0.38), bg_color)
    x = Inches(0.9)
    for vi, val in enumerate(row):
        clr = ACCENT if vi == 6 and val not in ("RLE", "BWT") else TEXT_DARK
        sz = 11 if vi >= 4 else 10
        add_text(slide, x, y + Inches(0.04), col_w[vi], Inches(0.3),
                 val, size=sz, color=clr)
        x += col_w[vi]
    y += Inches(0.40)

add_text(slide, Inches(0.8), Inches(5.6), Inches(11.5), Inches(0.4),
         "对比方案：zlib (Deflate, C)  |  bzip2 (BWT, C)  |  lzma (LZ77+区间编码, C)  |  Pure Huffman (Python 消融基线)",
         size=14, bold=True, color=TEXT_DARK)
add_text(slide, Inches(0.8), Inches(6.1), Inches(11.5), Inches(0.4),
         "评测指标：压缩率（压缩后/原始）  |  压缩/解压耗时  |  内存峰值",
         size=14, color=TEXT_GRAY)
slide_number(slide, 9)

# ═══════════════════════════════════════════
# 10. 压缩率图
# ═══════════════════════════════════════════
slide = add_slide(WHITE)
title_bar(slide, "压缩率对比", "实验结果")
img_path = os.path.join(BASE, "fig_ratio.png")
if os.path.exists(img_path):
    slide.shapes.add_picture(img_path, Inches(0.3), Inches(1.4), width=Inches(12.7))
slide_number(slide, 10)

# ═══════════════════════════════════════════
# 11. 关键结果
# ═══════════════════════════════════════════
slide = add_slide(WHITE)
title_bar(slide, "关键结果分析", "实验结果")
cards_data = [
    ("正弦信号", [
        ("LOC-COMP", "58.0%", GREEN_ACC),
        ("zlib", "99.4%", RED_ACC),
        ("bzip2", "80.7%", TEXT_GRAY),
        ("lzma", "80.1%", TEXT_GRAY),
    ], "DPCM 转高熵→低熵差值\n领先 zlib 41 个百分点", GREEN_ACC),
    ("混合2（零+正弦）", [
        ("LOC-COMP", "44.6%", GREEN_ACC),
        ("zlib", "44.7%", TEXT_GRAY),
        ("bzip2", "35.4%", TEXT_GRAY),
        ("lzma", "35.8%", TEXT_GRAY),
    ], "三策略协同：RLE+BWT+DPCM\n与 zlib 基本持平", ACCENT),
    ("英文圣经", [
        ("LOC-COMP", "36.2%", GREEN_ACC),
        ("Pure Huffman", "56.8%", RED_ACC),
        ("zlib", "28.6%", TEXT_GRAY),
        ("bzip2", "21.1%", TEXT_GRAY),
    ], "BWT 相比 Huffman 降 36%\nbzip2 最佳（C 实现）", ORANGE_ACC),
]
for gi, (title, rows, note, nclr) in enumerate(cards_data):
    x = Inches(0.5 + gi * 4.2)
    add_rounded_rect(slide, x, Inches(1.6), Inches(3.9), Inches(4.5), CARD_BG, BORDER)
    add_rect(slide, x + Inches(0.15), Inches(1.75), Inches(0.08), Inches(0.35), nclr)
    add_text(slide, x + Inches(0.4), Inches(1.7), Inches(3.2), Inches(0.4),
             title, size=18, bold=True, color=nclr)
    y = Inches(2.3)
    for name, val, clr in rows:
        add_text(slide, x + Inches(0.4), y, Inches(2), Inches(0.32), name, size=15,
                 bold=(name == "LOC-COMP"), color=clr)
        add_text(slide, x + Inches(2.5), y, Inches(1.2), Inches(0.32), val, size=15,
                 bold=(name == "LOC-COMP"), color=clr, align=PP_ALIGN.RIGHT)
        y += Inches(0.35)
    add_text(slide, x + Inches(0.4), y + Inches(0.2), Inches(3.2), Inches(0.8),
             note, size=14, color=TEXT_GRAY, align=PP_ALIGN.CENTER)
slide_number(slide, 11)

# ═══════════════════════════════════════════
# 12. 时间
# ═══════════════════════════════════════════
slide = add_slide(WHITE)
title_bar(slide, "时间性能：压缩耗时", "LOC-COMP 2.4s vs zlib 25ms，瓶颈在 BWT 惰性排序（占70%）")
if os.path.exists(img_path.replace("ratio", "ctime")):
    slide.shapes.add_picture(img_path.replace("ratio", "ctime"),
                             Inches(0.3), Inches(1.5), width=Inches(12.7))
slide_number(slide, 12)

# ═══════════════════════════════════════════
# 13. 解压
# ═══════════════════════════════════════════
slide = add_slide(WHITE)
title_bar(slide, "时间性能：解压耗时", "压缩 2.4s → 解压 232ms（10:1），逆 BWT 无需排序")
if os.path.exists(img_path.replace("ratio", "dtime")):
    slide.shapes.add_picture(img_path.replace("ratio", "dtime"),
                             Inches(0.3), Inches(1.5), width=Inches(12.7))
slide_number(slide, 13)

# ═══════════════════════════════════════════
# 14. 内存
# ═══════════════════════════════════════════
slide = add_slide(WHITE)
title_bar(slide, "内存开销对比", "BWT 惰性比较：67MB/块 → 300KB/块，与 zlib 同级")
mem_data = [
    ("LOC-COMP (BWT 路径)", "索引数组 + 惰性比较", "350 KB", PRIMARY, True),
    ("LOC-COMP (非 BWT)", "Counter + 堆 + 缓冲", "10--50 KB", ACCENT, True),
    ("zlib", "32KB 滑动窗口 + 哈希链", "260 KB", TEXT_DARK, False),
    ("bzip2", "100--900KB 数据块 + BWT", "1--5 MB", TEXT_DARK, False),
    ("lzma", "可配字典(默认 8MB)", "64 MB", TEXT_DARK, False),
]
y = Inches(1.8)
for algo, struct, mem, clr, highlight in mem_data:
    bg = LIGHT if highlight else None
    add_rounded_rect(slide, Inches(1.0), y, Inches(11.0), Inches(0.72), bg or CARD_BG,
                     BORDER if not highlight else None)
    add_text(slide, Inches(1.3), y + Inches(0.12), Inches(3.5), Inches(0.45),
             algo, size=17, bold=highlight, color=clr)
    add_text(slide, Inches(5.0), y + Inches(0.12), Inches(4.5), Inches(0.45),
             struct, size=15, color=TEXT_GRAY)
    add_text(slide, Inches(9.8), y + Inches(0.12), Inches(2.2), Inches(0.45),
             mem, size=18, bold=True, color=clr)
    y += Inches(0.82)

add_text(slide, Inches(1.0), Inches(5.8), Inches(11), Inches(0.5),
         "LOC-COMP 内存与 zlib 同量级，显著低于 bzip2/lzma",
         size=16, bold=True, color=PRIMARY, align=PP_ALIGN.CENTER)
slide_number(slide, 14)

# ═══════════════════════════════════════════
# 15. 讨论1: H2 边界
# ═══════════════════════════════════════════
slide = add_slide(WHITE)
title_bar(slide, "讨论：H₂ 的分辨力边界", "二阶熵的内在局限")
add_rounded_rect(slide, Inches(0.8), Inches(1.6), Inches(11.5), Inches(4.8), CARD_BG, BORDER)
add_text(slide, Inches(1.2), Inches(1.8), Inches(10.5), Inches(0.5),
         "BWT 利用 3 字节以上字串重复 → H₂ 只度量相邻两字节 → 不在同一阶数上",
         size=20, bold=True, color=PRIMARY)
add_bullets(slide, Inches(1.2), Inches(2.5), Inches(10), Inches(3.5), [
    "H₁/H₂ 能可靠挑出极端情况（RLE / DPCM / SKIP）",
    "但不能进一步细分中熵区域 → BWT 作为默认兜底覆盖广阔区间",
    "这不是调参问题，是二阶熵的天然天花板",
    "",
    "引入三阶熵 H₃？",
    "  · 计算复杂度与 H₂ 同级（O(n)），但统计空间暴增至 256³ = 1678 万",
    "  · 当前 8192B 块内最多 8190 组三元组观测 → 估计方差极大",
    "  · 需要 64KB+ 的块才有可靠估计 → 与当前分块粒度矛盾",
], size=15, color=TEXT_DARK, spacing=4)
slide_number(slide, 15)

# ═══════════════════════════════════════════
# 16. 讨论2: 块间冗余
# ═══════════════════════════════════════════
slide = add_slide(WHITE)
title_bar(slide, "讨论：块间冗余——当前主要短板", "混合1 中 zlib 大幅领先 LOC-COMP（24.0% vs 51.1%）")
add_rounded_rect(slide, Inches(0.8), Inches(1.6), Inches(11.5), Inches(2.0), CARD_BG, BORDER)
add_text(slide, Inches(1.2), Inches(1.7), Inches(10.5), Inches(0.4),
         "原因", size=18, bold=True, color=RED_ACC)
add_bullets(slide, Inches(1.2), Inches(2.2), Inches(10), Inches(1.2), [
    "10 段完全相同的圣经片段交替出现",
    "zlib LZ77：跨块回溯指针 → 距离≈10KB，长度≈8KB，3 字节即可复现",
    "LOC-COMP：每块独立 BWT+Huffman → 块间无法共享字典",
], size=15)
add_rounded_rect(slide, Inches(0.8), Inches(3.9), Inches(11.5), Inches(2.0), CARD_BG, BORDER)
add_text(slide, Inches(1.2), Inches(4.0), Inches(10.5), Inches(0.4),
         "改进方向", size=18, bold=True, color=GREEN_ACC)
add_bullets(slide, Inches(1.2), Inches(4.5), Inches(10), Inches(1.2), [
    "扩大 MAX_BLOCK（8KB → 64KB）—— 减少块数，增大 BWT 排序窗口",
    "跨块字典共享 —— 相邻同策略块合并压缩或建立回溯引用",
    "这是分块架构 vs 流式架构的固有取舍",
], size=15)
slide_number(slide, 16)

# ═══════════════════════════════════════════
# 17. 总结
# ═══════════════════════════════════════════
slide = add_slide(WHITE)
title_bar(slide, "总  结")
summaries = [
    ("✓", "H₁/H₂ 联合判决有效", "8 种数据无策略失效。DPCM 下限 + H₂ 辅助 RLE 是关键设计", GREEN_ACC),
    ("✓", "特定数据需特定策略", "正弦信号 LOC 58.0% vs zlib 99.4%，领先 41pp", GREEN_ACC),
    ("✓", "分块自适应验证", "混合2 上 LOC 与 zlib 持平（44.6% vs 44.7%）", GREEN_ACC),
    ("✓", "内存可控", "BWT 惰性排序：67MB→300KB/块，与 zlib 同级", GREEN_ACC),
    ("✓", "教学级实现", "~400 行纯 Python，在特定数据上接近工业压缩器", GREEN_ACC),
    ("△", "诚实局限", "H₂ 分辨力天花板 / 块间冗余 / Python 速度 ~100×", ORANGE_ACC),
]
y = Inches(1.5)
for icon, title, desc, clr in summaries:
    add_rounded_rect(slide, Inches(1.0), y, Inches(11.0), Inches(0.75), CARD_BG, BORDER)
    add_text(slide, Inches(1.3), y + Inches(0.12), Inches(0.4), Inches(0.5),
             icon, size=20, bold=True, color=clr)
    add_text(slide, Inches(1.8), y + Inches(0.08), Inches(3.5), Inches(0.35),
             title, size=17, bold=True, color=TEXT_DARK)
    add_text(slide, Inches(1.8), y + Inches(0.42), Inches(9.5), Inches(0.3),
             desc, size=13, color=TEXT_GRAY)
    y += Inches(0.85)
slide_number(slide, 17)

# ═══════════════════════════════════════════
# 18. 未来
# ═══════════════════════════════════════════
slide = add_slide(WHITE)
title_bar(slide, "未来方向")
for ci, (title, items) in enumerate([
        ("工程落地", [
            "C 扩展重写 BWT 排序（后缀数组 SA-IS，O(n)）",
            "Huffman 查表式批量编解码",
            "流式压缩接口（在线分块）",
            "自适应参数在线学习",
            "跨块字典共享",
        ]),
        ("理论扩展", [
            "三阶熵 H₃ 的利用（需 64KB+ 块大小）",
            "率失真理论的有损扩展",
            "与神经网络压缩的集成",
        ]),
]):
    x = Inches(0.8 + ci * 6.2)
    add_rounded_rect(slide, x, Inches(1.6), Inches(5.8), Inches(4.5), CARD_BG, BORDER)
    add_text(slide, x + Inches(0.3), Inches(1.7), Inches(5), Inches(0.5),
             title, size=22, bold=True, color=PRIMARY)
    add_rect(slide, x + Inches(0.3), Inches(2.2), Inches(2.5), Inches(0.03), ACCENT)
    add_bullets(slide, x + Inches(0.3), Inches(2.5), Inches(5), Inches(3.2),
                items, size=16, color=TEXT_DARK)
slide_number(slide, 18)

# ═══════════════════════════════════════════
# 19. 致谢
# ═══════════════════════════════════════════
slide = add_slide(DARK_BG)
add_rect(slide, Inches(0), Inches(0), W, Inches(0.08), ACCENT)
add_rect(slide, Inches(0), Inches(7.42), W, Inches(0.08), ACCENT)
add_text(slide, Inches(1), Inches(2.0), Inches(11), Inches(1.5),
         "谢谢！", size=64, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
add_rect(slide, Inches(5.5), Inches(3.5), Inches(2.3), Inches(0.04), ACCENT)
add_text(slide, Inches(1), Inches(4.0), Inches(11), Inches(0.6),
         "LOC-COMP：高阶熵引导的自适应分块压缩器", size=22, bold=True, color=ACCENT, align=PP_ALIGN.CENTER)
add_text(slide, Inches(1), Inches(5.0), Inches(11), Inches(0.5),
         "信息论课程大作业", size=18, color=TEXT_LIGHT, align=PP_ALIGN.CENTER)

# ═══════════════════════════════════════════
# 保存
# ═══════════════════════════════════════════
out = os.path.join(BASE, "答辩.pptx")
prs.save(out)
print(f"✓ 已保存: {out}")
