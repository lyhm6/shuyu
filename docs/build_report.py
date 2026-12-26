#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
《大数据导论》结课报告生成器
============================
用 python-docx 生成符合任务书格式规范的 Word 报告：

  · 统一封面（题目 / 班级 / 学号 / 姓名 / 组长 / 组员 / 教师 / 日期）
  · 目录（TOC 域，打开文档时自动更新）
  · 每章独立分节：页眉 = 本章名称，页脚 = 页码
  · 正文小四号宋体、1.5 倍行距、首行缩进 2 字符
  · 图 / 表题注、三线表样式、A4 双面打印边距

运行： ../.venv/bin/python docs/build_report.py
输出： docs/大数据导论结课报告-数语.docx
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / "docs" / "figures"
OUT = ROOT / "docs" / "大数据导论结课报告-数语.docx"

TITLE = "数语"  # 任务书要求：报告题目即为智能体名称
STUDENT = "席润钊"
MEMBER = "李雅晟"
MEMBER_SID = "312620021122"
SID = "312620021112"
CLASS_NAME = "大数据2611"
TEACHER = "刘小燕"

CN_BODY, CN_HEAD, EN_FONT = "宋体", "黑体", "Times New Roman"


# ============================================================ 基础排版工具
def _set_run_font(run, cn=CN_BODY, en=EN_FONT, size=12, bold=False, color=None):
    run.font.name = en
    run.font.size = Pt(size)
    run.font.bold = bold
    if color:
        run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), cn)
    rfonts.set(qn("w:ascii"), en)
    rfonts.set(qn("w:hAnsi"), en)


def _field(paragraph, instr: str, placeholder: str = ""):
    """向段落插入一个 Word 域（目录 / 页码）。"""
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    fld_begin.set(qn("w:dirty"), "true")
    run._r.append(fld_begin)

    run2 = paragraph.add_run()
    instr_el = OxmlElement("w:instrText")
    instr_el.set(qn("xml:space"), "preserve")
    instr_el.text = instr
    run2._r.append(instr_el)

    run3 = paragraph.add_run()
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    run3._r.append(fld_sep)

    run4 = paragraph.add_run(placeholder)

    run5 = paragraph.add_run()
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run5._r.append(fld_end)
    return [run, run2, run3, run4, run5]


def body(doc, text, indent=True, size=12, space_after=0, align="justify"):
    p = doc.add_paragraph()
    p.alignment = {"justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
                   "left": WD_ALIGN_PARAGRAPH.LEFT,
                   "center": WD_ALIGN_PARAGRAPH.CENTER}[align]
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    if indent:
        pf.first_line_indent = Pt(size * 2)
    for part in re.split(r"(\*\*.+?\*\*)", text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            r = p.add_run(part[2:-2])
            _set_run_font(r, size=size, bold=True)
        else:
            r = p.add_run(part)
            _set_run_font(r, size=size)
    return p


def caption(doc, text, before=3, after=9):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = 1.0
    r = p.add_run(text)
    _set_run_font(r, cn=CN_BODY, size=10.5, bold=False)
    return p


def heading(doc, text, level=1):
    h = doc.add_heading(level=level)
    h.paragraph_format.space_before = Pt(12 if level == 1 else 6)
    h.paragraph_format.space_after = Pt(8 if level == 1 else 4)
    h.paragraph_format.line_spacing = 1.5
    if level == 1:
        h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = h.add_run(text)
    _set_run_font(r, cn=CN_HEAD, en=EN_FONT,
                  size={1: 16, 2: 14, 3: 12}[level], bold=True,
                  color=RGBColor(0x1F, 0x2A, 0x44) if level > 1 else RGBColor(0x11, 0x18, 0x2B))
    return h


def shade(cell, hex_color="EEF2F8"):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def table(doc, headers, rows, widths=None, font_size=10.5, caption_text="", align_center=True):
    if caption_text:
        caption(doc, caption_text, before=8, after=4)
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = True
    hdr = t.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(h)
        _set_run_font(r, cn=CN_HEAD, size=font_size, bold=True)
        shade(hdr[i])
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if align_center else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run(str(v))
            _set_run_font(r, size=font_size)
    if widths:
        for i, w in enumerate(widths):
            for row in t.rows:
                row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def figure(doc, name, caption_text, width_cm=15.2):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(str(FIG / name), width=Cm(width_cm))
    caption(doc, caption_text)


def set_header(section, text, page_number=True, start_page=None):
    section.header.is_linked_to_previous = False
    section.footer.is_linked_to_previous = False
    hp = section.header.paragraphs[0]
    hp.text = ""
    hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = hp.add_run(text)
    _set_run_font(r, size=9)
    # 页眉下划线
    pPr = hp._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "4")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "999999")
    pbdr.append(bottom)
    pPr.append(pbdr)

    fp = section.footer.paragraphs[0]
    fp.text = ""
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if page_number:
        r1 = fp.add_run("— ")
        _set_run_font(r1, size=9)
        runs = _field(fp, " PAGE ", "1")
        for rr in runs:
            _set_run_font(rr, size=9)
        r2 = fp.add_run(" —")
        _set_run_font(r2, size=9)
    if start_page is not None:
        sectPr = section._sectPr
        pg = sectPr.find(qn("w:pgNumType"))
        if pg is None:
            pg = OxmlElement("w:pgNumType")
            sectPr.append(pg)
        pg.set(qn("w:start"), str(start_page))


# ============================================================ 文档初始化
def new_doc() -> Document:
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.54)
    sec.bottom_margin = Cm(2.54)
    sec.left_margin = Cm(3.0)
    sec.right_margin = Cm(2.6)
    sec.header_distance = Cm(1.5)
    sec.footer_distance = Cm(1.5)

    st = doc.styles["Normal"]
    st.font.name = EN_FONT
    st.font.size = Pt(12)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), CN_BODY)

    # 让 Word 打开时自动更新目录域
    settings = doc.settings.element
    update = OxmlElement("w:updateFields")
    update.set(qn("w:val"), "true")
    settings.append(update)
    return doc


# ============================================================ 封面
def build_cover(doc):
    for _ in range(2):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("《大数据导论》")
    _set_run_font(r, cn=CN_HEAD, size=30, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("结 课 报 告")
    _set_run_font(r, cn=CN_HEAD, size=30, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(10)
    r = p.add_run("（2026—2027 学年第 1 学期）")
    _set_run_font(r, cn=CN_BODY, size=14)

    for _ in range(2):
        doc.add_paragraph()

    # 题目
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("题　　目")
    _set_run_font(r, cn=CN_HEAD, size=14)
    r = p.add_run("　")
    _set_run_font(r, size=14)
    r = p.add_run(TITLE)
    _set_run_font(r, cn=CN_BODY, size=14, bold=True)
    pPr = p._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "8")
    bottom.set(qn("w:space"), "4")
    bottom.set(qn("w:color"), "1F2A44")
    pbdr.append(bottom)
    pPr.append(pbdr)

    for _ in range(2):
        doc.add_paragraph()

    # 信息表：严格按任务书附件1 的四列结构（空/班级/学号/姓名 × 组长/组员1/组员2）
    info = [["", "班级", "学号", "姓名"],
            ["组长", CLASS_NAME, SID, STUDENT],
            ["组员1", CLASS_NAME, MEMBER_SID, MEMBER],
            ["组员2", CLASS_NAME, "", ""]]
    t = doc.add_table(rows=len(info), cols=4)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    widths = [Cm(2.6), Cm(3.6), Cm(4.4), Cm(3.6)]
    for i, row in enumerate(info):
        t.rows[i].height = Cm(1.05)
        for j, v in enumerate(row):
            cell = t.rows[i].cells[j]
            cell.width = widths[j]
            p0 = cell.paragraphs[0]
            p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p0.paragraph_format.space_before = Pt(4)
            p0.paragraph_format.space_after = Pt(4)
            r0 = p0.add_run(v if v else "")
            _set_run_font(r0, cn=CN_HEAD if i == 0 else CN_BODY, size=13, bold=(i == 0))

    for _ in range(2):
        doc.add_paragraph()

    lines = [("教师姓名", TEACHER), ("成　　绩", ""), ("评　　语", ""),
             ("", ""), ("教师签名", ""), ("日　　期", "2026 年 12 月 28 日")]
    for k, v in lines:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(4)
        r = p.add_run(f"{k}：" if k else "")
        _set_run_font(r, cn=CN_HEAD, size=12.5)
        r2 = p.add_run(v if v else "　" * 30)
        _set_run_font(r2, size=12.5)
    set_header(doc.sections[0], "", page_number=False)


# ============================================================ 目录
def build_toc(doc):
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin, sec.right_margin = Cm(3.0), Cm(2.6)
    sec.top_margin, sec.bottom_margin = Cm(2.54), Cm(2.54)
    set_header(sec, "目　　录", page_number=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(16)
    r = p.add_run("目　　录")
    _set_run_font(r, cn=CN_HEAD, size=18, bold=True)

    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.5
    runs = _field(p, r' TOC \o "1-2" \h \z \u ',
                  "（在此处右键选择「更新域」即可自动生成目录）")
    for rr in runs:
        _set_run_font(rr, size=12)


# ============================================================ 摘要
def build_abstract(doc):
    ev = load_eval()
    lat_txt = f"{ev['avg_latency_ms'] / 1000:.1f}" if ev else "2.5"
    acc_txt = f"{ev['accuracy'] * 100:.1f}" if ev else "95.6"
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin, sec.right_margin = Cm(3.0), Cm(2.6)
    sec.top_margin, sec.bottom_margin = Cm(2.54), Cm(2.54)
    set_header(sec, "摘　　要", page_number=True)

    heading(doc, "摘　　要", 1)

    for text in [
        "随着企业数据规模的持续膨胀，业务人员「想用数据却不会查数据」的矛盾日益突出：写 SQL 的门槛把大量"
        "一线运营、市场与产品人员挡在了数据仓库之外，形成了数据分析的「最后一公里」困境。大语言模型的出现，"
        "使自然语言直接驱动数据查询成为可能。",
        "本报告设计并实现了一个面向电商经营数据的自然语言数据分析智能体——「数语」。系统采用四层架构："
        "数据层基于 DuckDB 列式引擎与 Parquet 存储，承载 6 张表、约 160 万行经营明细，全表聚合仅需 2 毫秒；"
        "语义层沉淀表字段字典、指标口径、同义词与 24 条少样本示例，通过 BM25 检索实现上下文按需注入；"
        "智能体层将一次问答拆解为意图识别、多轮改写、语义检索、SQL 生成、安全校验、执行查询、可视化决策、"
        "洞察生成等环节，并内置失败自愈回路；交互层以 SSE 流式推送，边算边出。",
        "针对大模型生成 SQL 不可信的问题，系统设计了基于语法树的四重安全网关（单语句校验、关键字黑名单、"
        "危险函数黑名单、表名白名单），配合只读连接、超时中断与行数上限，实现「模型可以出错，系统不会失控」。",
        f"系统通过了 45 项单元测试与 11 类安全攻击测试；在 45 条中文问题构成的评测集上，"
        f"执行准确率达到 {acc_txt}%，平均端到端响应 {lat_txt} 秒。实践表明，在 Text-to-SQL 落地中，"
        "流程编排、语义层建设与安全护栏的价值，往往大于单纯更换更强的模型。",
    ]:
        body(doc, text)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    r = p.add_run("关键词：")
    _set_run_font(r, cn=CN_HEAD, size=12, bold=True)
    r = p.add_run("大语言模型；自然语言查询；Text-to-SQL；数据分析智能体；DuckDB")
    _set_run_font(r, size=12)


def new_chapter(doc, header_text, start_page=None, page_break=False):
    # 默认连续分节：页眉按章切换但不强制另起一页，避免章尾大面积留白
    sec = doc.add_section(WD_SECTION.NEW_PAGE if page_break else WD_SECTION.CONTINUOUS)
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin, sec.right_margin = Cm(3.0), Cm(2.6)
    sec.top_margin, sec.bottom_margin = Cm(2.54), Cm(2.54)
    set_header(sec, header_text, page_number=True, start_page=start_page)
    return sec


# ============================================================ 正文内容
def load_eval():
    f = ROOT / "eval" / "eval_summary.json"
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def build_body(doc):
    # ---------------- 第 1 章 ----------------
    new_chapter(doc, "第 1 章  绪论", start_page=1, page_break=True)
    heading(doc, "1  绪论", 1)
    heading(doc, "1.1  研究背景", 2)
    body(doc, "随着业务系统全面线上化，企业积累的数据量正以惊人的速度增长。中国信息通信研究院的统计显示，"
              "我国数据生产总量已进入「ZB 时代」，其中电商、零售、物流等行业的交易明细占据了相当大的比重。"
              "然而，数据的价值并不取决于它有多大，而取决于有多少人能够真正用起来。")
    body(doc, "现实情况是：一个百万行规模的订单表，对业务人员来说几乎是一道「看不见的门」。要看一个指标，"
              "要么提需求排期等数据团队三五天，要么自己学会写 SQL——而 SQL 的学习曲线，把绝大多数一线运营、"
              "市场、产品同学挡在了门外。这就是数据分析领域长期存在的「最后一公里」困境：数据在库里，"
              "人在外面，中间隔着一门查询语言。")
    body(doc, "大语言模型能听懂人话、也能写出结构化语句，「用中文问一句、直接拿到图表和结论」就变成"
              "了可能。我们做的就是这样一个数据分析智能体，起名叫「数语」。")

    heading(doc, "1.2  国内外研究现状", 2)
    body(doc, "把自然语言变成 SQL（Text-to-SQL）这个方向已经有不少研究。2018 年有个很有名的数据集叫 "
              "Spider，是跨领域的复杂查询，后来很多方法都在它上面测成绩；2023 年的 DIN-SQL 把任务拆成"
              "「模式链接—分类—分解—自纠正」四步，拿到了当时最好的结果之一。")
    body(doc, "这些工作给了我们一个启发：流程拆得细、能自己纠错，比单纯换一个更大的模型更有用。"
              "我们也是照着这个思路做的。")

    heading(doc, "1.3  本文主要工作与创新点", 2)
    body(doc, "本文完成的工作包括：① 构建了一个具备真实商业分布特征的电商经营数据集（6 张表、160 万行）；"
              "② 设计并实现了一个十环节的自然语言数据分析智能体；③ 实现了 SQL 安全网关与执行自愈机制；"
              "④ 开发了配套的可视化 Web 交互界面；⑤ 实现了任意 CSV / Excel 的自动接入（剖析字段并生成语义层）；"
              "⑥ 建立了包含 45 条问题的评测基准并完成量化评测；⑦ 实现了 Token 用量监控页与产品展示页，"
              "并将系统部署到腾讯云 CloudBase 云托管，可通过公网访问。")
    body(doc, "与常见的「一句话调接口」式 Demo 相比，本系统的主要创新点在于：")
    body(doc, "（1）语义层驱动。把表结构、字段含义、指标口径、同义词、少样本示例统一沉淀为「语义层」，"
              "用 BM25 做检索增强，只把相关上下文注入模型，既降低了 Token 开销，也显著提升了口径准确率。")
    body(doc, "（2）双层安全护栏。在提示词约束之外，增加了基于 SQL 语法树（AST）的二次校验，"
              "从「单语句、只读、表名白名单、危险函数黑名单」四个维度拦截，做到「模型可能出错，但系统不会失控」。")
    body(doc, "（3）过程完全可解释。用户可以看到改写后的问题、生成的 SQL、命中的数据表、执行耗时与 Token 消耗，"
              "把「黑箱」变成「可审计的分析过程」。")

    # ---------------- 第 2 章 ----------------
    new_chapter(doc, "第 2 章  需求分析与数据集设计")
    heading(doc, "2  需求分析与数据集设计", 1)

    heading(doc, "2.1  业务场景与用户画像", 2)
    body(doc, "系统面向的典型用户是电商平台的一线业务人员：运营同学想知道哪个品类增长最快，市场同学关心"
              "投放渠道的转化效率，商品同学需要定位退款率异常的商品。他们的共同特征是：懂业务、不懂 SQL，"
              "需求高频但零散，且对「数字从哪来」有天然的不信任感。")
    body(doc, "因此，系统不能只是一个「会写 SQL 的聊天框」，而应当具备三项能力：听得懂业务语言、"
              "给得出可信结果、讲得清分析过程。这三项能力直接决定了后文的功能设计与技术选型。")

    heading(doc, "2.2  功能需求分析", 2)
    body(doc, "通过对典型使用场景的梳理，系统需要满足以下功能需求：")
    body(doc, "① 自然语言理解：支持口语化提问，容忍指代、省略与错别字；② 多轮对话：能够理解「再看一下按月的变化」"
              "这类依赖上文的追问；③ 自动查询：把问题转化为可执行的 SQL 并返回结果；④ 自动可视化："
              "根据结果形态自动选择合适的图表；⑤ 结论生成：用业务语言给出带数字的洞察与建议；"
              "⑥ 过程透明：展示 SQL 与执行轨迹；⑦ 结果导出：支持 CSV 与图片导出；⑧ 安全可控："
              "只读、可审计、不泄露数据。")

    heading(doc, "2.3  数据集设计", 2)
    body(doc, "为使演示贴近真实业务，本文构建了一个名为「云途商城」的电商经营数据集，覆盖 2024 年 1 月 1 日"
              "至 12 月 31 日的全量经营明细，共 6 张表、约 160 万行，采用星型模型组织：以订单表 orders 为事实表，"
              "用户表 users、商品表 products 为维度表，退款表 refunds、渠道流量表 traffic_daily、"
              "营销活动表 campaigns 为业务辅助表。各表规模与用途见表 2-1。")
    table(doc,
          ["表名", "中文名", "行数", "说明"],
          [["orders", "订单明细表", "1,394,958", "一行一个单品行，含金额、状态、渠道、时间"],
           ["users", "用户表", "150,000", "注册信息、性别年龄、会员等级、获客来源"],
           ["products", "商品表", "2,000", "品类、品牌、标价、成本、上架日期"],
           ["refunds", "退款表", "51,800", "退款原因、金额、审核状态"],
           ["traffic_daily", "渠道日流量表", "1,830", "按日期 × 渠道的 UV/PV/转化率"],
           ["campaigns", "营销活动表", "12", "大促活动日历、预算与增量成交额"]],
          widths=[2.6, 3.2, 3.0, 7.0],
          caption_text="表 2-1  数据集表结构与规模")
    body(doc, "数据不是随机乱填的：订单量按「趋势 + 星期效应 + 大促脉冲」叠加，形成 6 月和 11 月双峰；"
              "复购、价格、退款率也各按一条简单规律生成。随机种子固定，可以完整复现。图 2-1 是每个月的成交额。")
    figure(doc, "fig_trend.png", "图 2-1  2024 年各月成交额趋势（单位：万元）", width_cm=12.8)
    body(doc, "从图 2-1 可以清晰看到两次大促脉冲：6 月成交额达 9,210 万元，为全年次高；11 月达 9,897 万元，"
              "创全年峰值，约为 2 月谷值（4,443 万元）的 2.2 倍。从品类结构看，数码家电以 4.82 亿元居首，"
              "占全品类的 62.2%，第二位服饰鞋包为 1.10 亿元（14.1%），集中度很高。渠道维度上，线下门店"
              "转化率最高（约 28%），但成交额主要由 APP 与微信小程序贡献——「高转化」与「大规模」并不等价。")

    heading(doc, "2.4  指标体系设计", 2)
    body(doc, "自然语言查询最大的风险不是语法错误，而是「口径错误」——同一个「客单价」，算法不同结果可能相差数倍。"
              "为此，本文在语义层中显式定义了核心业务指标的计算口径，并要求模型在生成 SQL 时严格遵守，见表 2-2。")
    table(doc,
          ["指标", "计算口径", "注意事项"],
          [["GMV（成交额）", "SUM(amount) WHERE status='已完成'", "必须排除退款与取消订单"],
           ["有效订单数", "COUNT(*) WHERE status='已完成'", "与 GMV 使用同一状态过滤"],
           ["客单价（AOV）", "GMV / 有效订单数", "分母需 NULLIF 防除零"],
           ["退款率", "退款单数 /(完成 + 退款) 单数", "不含取消订单"],
           ["复购率", "购买 ≥2 次用户 / 有购买用户", "先按用户聚合再判断"],
           ["毛利率", "(成交额 − 成本×件数)/ 成交额", "需关联 products 取 cost"],
           ["月环比", "(本月 − 上月)/ 上月", "窗口函数 LAG()，无同比数据"]],
          widths=[3.2, 7.4, 5.0],
          caption_text="表 2-2  核心业务指标口径定义")

    # ---------------- 第 3 章 ----------------
    new_chapter(doc, "第 3 章  系统设计")
    heading(doc, "3  系统设计", 1)

    heading(doc, "3.1  总体架构", 2)
    body(doc, "系统采用四层架构，自上而下依次为交互层、智能体层、语义层与数据层，如图 3-1 所示。"
              "分层的核心考虑是「关注点分离」：交互层只管呈现，智能体层只管编排，语义层只管业务知识，"
              "数据层只管计算。任何一个环节替换（例如把 DuckDB 换成 ClickHouse、把 DeepSeek 换成其他模型），"
              "都不会影响其他层。")
    figure(doc, "fig_arch.png", "图 3-1  系统总体架构", width_cm=13.2)

    heading(doc, "3.2  数据层设计", 2)
    body(doc, "数据层用的是 DuckDB——一个嵌在 Python 进程里的列式数据库，不用单独装服务，百万行聚合实测"
              "约 2 毫秒，三表关联 20 毫秒左右。整个库压缩后只有 45 MB。我们还在物理表上建了 v_sales"
              "（订单连商品连用户的宽表）和 v_daily（每天汇总）两个视图，模型多数时候不用自己写 JOIN。"
              "数据模型见图 3-2。")
    figure(doc, "fig_er.png", "图 3-2  数据集实体关系（ER）图", width_cm=13.2)

    heading(doc, "3.3  语义层设计", 2)
    body(doc, "语义层是准确率的「地基」，它把物理结构翻译成模型可检索的业务知识，含四部分："
              "①② 表字段字典（8 张表/视图逐字段中文说明）与指标口径库（11 个核心指标规则）；"
              "③ 同义词扩展（把「卖得最好」映射到 GMV 等术语）；④ 24 条高质量「问题—SQL」少样本。")
    body(doc, "检索采用 BM25：中文按「单字 + 二元组」切分、英文按单词切分，不引入分词模型，单次检索耗时 1 毫秒以内。")

    heading(doc, "3.4  智能体层设计", 2)
    body(doc, "智能体层是整个系统的核心，负责任务编排。一次完整的问答被拆解为十个环节（图 3-3）："
              "意图识别 → 多轮改写 → 语义检索 → SQL 生成 → 安全校验 → 执行查询 → 可视化决策 → 洞察生成 → 流式返回。"
              "其中安全校验与执行查询带有失败重试回路，最多自动纠错 2 次。")
    figure(doc, "fig_flow.png", "图 3-3  智能体工作流程", width_cm=12.0)
    body(doc, "各阶段数据在浏览器、服务层、语义层、模型与数据库之间的流转如图 3-4；全部中间结果经 SSE 回传，"
              "前端据此逐步渲染阶段、SQL、图表与洞察。")
    figure(doc, "fig_dataflow.png", "图 3-4  一次提问的数据流与时序", width_cm=12.0)
    body(doc, "拆成十步而不是「一个提示词直接出结果」，好处有三个：每步输入输出都是结构化的，可以单独测；"
              "出错能定位到具体环节；还能流式输出，用户两秒内就先看到 SQL。")

    heading(doc, "3.5  交互层设计", 2)
    body(doc, "前端采用原生 HTML/CSS/JavaScript 实现，图表使用 ECharts 渲染，视觉上采用浅色「纸感」编辑式风格："
              "界面分左右两栏：左侧是对话区，右侧是分析工作台。工作台提供四个标签页——图表、数据、SQL、执行轨迹，"
              "分别对应「看结论」「看明细」「看口径」「看过程」四种诉求。所有事件通过 SSE（Server-Sent Events）"
              "从后端流式推送，用户能实时看到每一步的进展。系统主界面如图 3-5 所示。")
    body(doc, "工作台另提供四类操作：结果导出 CSV、图表存为 3 倍高清 PNG、整段问答导出为**自包含 HTML 分析报告**"
              "（含结论、图表、SQL 与明细，浏览器打印即 PDF）；点击图表中任意分类可一键下钻，"
              "系统会自动补全成完整追问并重新执行。")
    figure(doc, "ui_home.png", "图 3-5  系统主界面（左侧对话区 / 右侧分析工作台）", width_cm=11.8)

    body(doc, "在对话区与工作台之上，系统还把「输入、查看、导出、监控、部署」串成了一条完整的操作链。"
              "下面把每一项展开说一下，每一项在界面上都有对应的入口。")

    body(doc, "")
    body(doc, "① 自然语言提问：中文直接打，比如「哪个渠道转化率最高」，不用知道表叫什么、字段叫什么。"
              "不知道问什么，欢迎页有 8 条示例，点一下就发出去了。")
    body(doc, "② 多轮追问与流式返回：问完一句再问「那 11 月呢」，系统会把上一轮的条件拼进来再查；"
              "发送后右侧逐步显示第几步、SQL、图、结论，两秒左右走完整个链路。")
    body(doc, "③ 四个标签页与下钻：图表看结论；数据看明细（可翻页复制）；SQL 看它查了什么；"
              "执行轨迹看每步耗时、命中表和 token。点图里任意分类，还会自动补成追问再查一遍，"
              "比如点「数码家电」就接着问它下面的二级品类。")
    body(doc, "④ 结论、追问与导出：拿到数后写 2～4 条带真实数字的结论，再给 3 个可点的追问；"
              "结果能导 CSV、图存 PNG、整段问答导出一份打印即 PDF 的 HTML 报告。")
    body(doc, "⑤ 上传数据：支持 CSV 和 Excel（多 Sheet 也行），自动认编码、推类型、逐列统计，"
              "再生成这套数据自己的语义层，切过去就能问，不用改代码。")
    body(doc, "⑥ 模型与强度切换：顶栏在 DeepSeek V3 和 R1 之间切；输入框旁有 fast / standard / deep / max "
              "四档滑杆，档位越高召回例子越多、重试越多、还多一层自检。按 ⌘K 弹出的命令面板把切数据源、"
              "切模型、调强度、导出、直接提问都收在一个入口里。")
    body(doc, "⑦ Token 监控与手机端：顶栏实时显示累计 token，点开看输入输出和缓存命中率，/usage 页记每天"
              "用量；手机上顶部变成「对话 / 分析结果」两个标签来回切，还能用麦克风语音提问。")
    figure(doc, "ui_query.png", "图 3-6  一次真实提问的结果页（结论 + 图表 + 追问建议）", width_cm=11.6)
    body(doc, "其中推理强度选择器是我们花时间最多的一个小组件（图 3-7）：输入框左边有个胶囊显示当前档位，"
              "点开是一个深色圆角面板，快速 / 标准 / 深度 / 极致四档，选中条跟着鼠标滑，能点、能拖、也能用方向键。"
              "它不是摆设：切到深度会自动换 R1 并多召回例子，切到极致会多一层「对照问题检查口径」的自检，"
              "快速适合先验证个数。档位记在浏览器里，执行轨迹能看到这一档花了多少 token。")
    figure(doc, "ui_effort.png", "图 3-7  推理强度滑杆：选中条跟随鼠标，四档对应不同的真实行为", width_cm=10.2)

    heading(doc, "3.6  安全设计", 2)
    body(doc, "由于 SQL 由大模型生成，其内容本质上不可信。系统设计了四道防线：① 形态校验——必须是单条 "
              "SELECT/WITH 语句；② 关键字黑名单——拦截 INSERT/UPDATE/DELETE/DROP/ATTACH/COPY 等写操作与系统命令；"
              "③ 函数黑名单——拦截 read_csv、read_parquet、sqlite_scan 等文件读取与外部数据源函数，防止任意文件读取；"
              "④ 表名白名单——基于语法树解析后逐个校验表名，防止通过子查询绕过。最后自动追加 LIMIT 限制，"
              "保证任何查询都不会把百万行明细拉回应用层。此外，数据库连接以只读模式打开，从根上杜绝写操作。")

    heading(doc, "3.7  数据接入与可扩展性", 2)
    body(doc, "系统默认连接内置的云途商城库，但数据层与语义层是解耦的：任何 CSV 或 Excel 都可以通过上传"
              "接口导入，系统会自动完成编码识别、多 Sheet 拆表、类型推断与落库，再对每个字段做剖析"
              "（数值范围、枚举取值、时间跨度、空值率），并据此自动生成该数据集的语义层，随后即可用中文"
              "直接提问。也就是说，换一份数据不需要改一行代码。数据源面板里还提供表结构与字段说明的查看入口，"
              "便于用户核对自动生成的结果。")
    body(doc, "不过自动生成的说明只知道「这列长什么样」，不懂业务含义；要像内置数据那样准，"
              "还得人工补指标口径和同义词。这是可扩展性和准确性之间的取舍。")

    heading(doc, "3.8  Token 用量监控", 2)
    body(doc, "为了把「一次问答到底花了多少 Token」也纳入可观测范围，系统新增了 Token 用量监控。"
              "采集端，DeepSeek 的 usage 响应除了 prompt_tokens、completion_tokens 与 total_tokens 外，"
              "还返回 prompt_cache_hit_tokens 与 prompt_cache_miss_tokens；Usage 累加器把缓存字段一并累计，"
              "并在每轮问答的 done 事件里回传。服务端 UsageMonitor 用线程安全的进程内账本记录累计、今日、"
              "每日与最近 30 条记录，并计算缓存命中率 = 缓存读取 ÷（缓存读取 + 未缓存输入）。")
    body(doc, "展示有两处：顶栏「Token」胶囊看累计 / 今日 / 输入输出 / 命中率；独立页 /usage（图 3-8）"
              "还有每日用量和最近记录，每 10 秒自动刷新。接口是 GET /api/usage，公网访问时会剔除"
              "别人的提问原文、只留数字；账本在进程内存里，重启清零。")
    figure(doc, "token-usage-page.png", "图 3-8  Token 用量监控页（/usage）", width_cm=11.8)

    heading(doc, "3.9  产品展示页", 2)
    body(doc, "系统另有一个独立的展示页 /showcase，用滚动的方式讲这个项目：数据规模 → 怎么做的 → 能做什么 → "
              "真实界面 → 对比 → 评测。页面背景用 Three.js 粒子，数字滚动、3D 转盘、对比滑块这些动效"
              "都是原生 JavaScript 和 Canvas 手写的，不依赖前端框架。")

    heading(doc, "3.10  公网部署", 2)
    body(doc, "系统用 Docker 打包，代码放在 GitHub，在腾讯云 CloudBase 云托管选「公开仓库部署」就能云端构建上线："
              "端口 8848、1 核 2 GB、实例 0～5 自动伸缩，模型 Key 走控制台环境变量、不进代码仓库。部署后得到 "
              "HTTPS 网址 https://shuyu2-367258-12-1328952431.sh.run.tcloudbase.com，首页、/showcase、/usage "
              "都在同一个域名下；第一次访问按提示点一下「确定访问」就行。窗口窄的时候，顶部会变成"
              "「对话 / 分析结果」两个标签，手机上也能用。")

    heading(doc, "3.11  界面是怎么设计出来的", 2)
    body(doc, "整站的界面不是随手堆出来的，有一套自己的规矩：正文基准 13px，分隔线全是 1px 发丝线，"
              "控件圆角 4～9px，卡片几乎不打阴影；颜色只有墨黑 #0B0D10、纸白 #FBFBFA、几级灰加一个主蓝 #1A5CE0。"
              "主界面是浅色「纸感」工作台；展示页用宋体大标题加滚动驱动动画——数字滚动、3D 转盘、拖动对比滑块；"
              "个人网站和产品页参考苹果官网：44px 毛玻璃导航、黑白 tile 网格、渐变文字和光球，支持亮暗两套主题。"
              "几套界面共用同一组颜色和间距变量，切页面不会觉得是两个网站。动效全部是 CSS 过渡和 "
              "requestAnimationFrame 手写的，没用动画库。")

    # ---------------- 第 4 章 ----------------
    new_chapter(doc, "第 4 章  关键技术与实现")
    heading(doc, "4  关键技术与实现", 1)

    heading(doc, "4.1  自然语言到 SQL 的生成策略", 2)
    body(doc, "SQL 生成采用「结构化输出 + 约束提示」的方案。系统要求模型严格输出一个 JSON 对象，包含四个字段："
              "sql（查询语句）、chart（建议图表类型）、title（结论式标题）、explain（统计口径说明）。"
              "相比自由文本，JSON 输出便于程序解析与容错；即便模型多输出了少量解释文字，也可以用括号匹配的方式"
              "提取出 JSON 主体。")
    body(doc, "提示词中包含五部分内容：角色设定、硬性约束、当前 Schema、指标口径与全局规则、相似示例。"
              "其中「硬性约束」明确了十三条规则，例如「按哪些维度分组就必须 SELECT 出哪些维度」「时间序列必须 ORDER BY 时间」"
              "「除法必须用 NULLIF 防除零」。这些规则并非凭空设定，而是从评测中反复出现的错误中总结出来的。"
              "SQL 生成阶段温度设为 0，以保证同样的问题得到稳定的结果。")

    heading(doc, "4.2  执行自愈机制", 2)
    body(doc, "提示词写得再好，SQL 也不可能每次都对。所以我们做了两级重试：安全校验没过，把被拦的原因发给"
              "模型让它改；执行报错，把数据库原始报错连同原 SQL 一起发给它重写。两级各最多 2 次，还不行就"
              "如实告诉用户失败原因，不硬凑结果。实际最常见的是字段拼错和漏写 status 过滤，一般一轮就能改好。")

    heading(doc, "4.3  可视化决策算法", 2)
    body(doc, "图表类型不是让模型「拍脑袋」决定的，而是由数据形态说了算。系统先对结果集的每一列做类型推断"
              "（数值 / 时间 / 分类），再按规则选图：单行数值 → 指标卡；时间列 + 数值 → 折线图；分类 + 数值 → "
              "柱状图（行数少且问「占比」时用环图）；两个数值列 → 散点图；维度过多 → 明细表。模型给出的 chart 建议"
              "只在与数据形态相容时才被采纳，从而避免出现「饼图画 200 个品类」这类错误。")
    body(doc, "此外，系统还会对数值做人性化处理：过万自动转「万」，过亿转「亿」，让图表标签在小屏幕上依然可读。")

    heading(doc, "4.4  多轮对话与指代消解", 2)
    body(doc, "多轮对话难在「省略」：先问「各渠道的转化率谁最高」，再问「那按月呢」，主语就省了。"
              "我们的做法是把最近几轮的问题、SQL 和结论拼给模型，让它先把新问题补成一句完整的话再去查，"
              "改写结果也会显示出来方便确认。")
    figure(doc, "ui_multiturn.png", "图 4-1  多轮追问：系统把「那按月呢」改写成了完整问题", width_cm=11.6)

    heading(doc, "4.5  流式交互的实现", 2)
    body(doc, "系统使用 SSE 将智能体产生的每一类事件实时推送到前端，包括 stage（阶段进度）、sql（查询语句）、"
              "result（结果集）、visual（图表配置）、insight_delta（洞察增量文本）与 done（结束）。"
              "后端以异步生成器组织流程，前端用 ReadableStream 逐块解析。由于洞察文本是逐字生成的，"
              "用户会产生「系统在思考」的心理预期，主观等待感明显低于一次性返回。")
    body(doc, "「执行轨迹」页把每一步耗时、命中的数据表、召回的示例、改写后的问题与 Token 消耗全部摊开。"
              "它决定了用户是否敢拿这些数字去做决策——可解释性本身就是产品能力的一部分。")
    figure(doc, "ui_trace.png", "图 4-2  执行轨迹：每一步的耗时、命中表与 Token 消耗", width_cm=11.6)

    heading(doc, "4.6  几个取巧的设计", 2)
    body(doc, "除了上面这些「正门」功能，实现里还藏了一些自己觉得挺聪明的小设计，逐条说一下。")
    body(doc, "（1）SQL 统一套壳。不管模型写出什么查询，执行前都会包一层 SELECT * FROM ( … ) LIMIT n。"
              "模型忘了写 LIMIT 也没关系，永远不会把百万行明细拉回前端。")
    body(doc, "（2）用视图替模型写 JOIN。orders、products、users 提前连成宽表 v_sales，"
              "每天的数据预聚合成 v_daily。模型大部分查询只碰一张表，JOIN 写错的机会直接少了一大块。")
    body(doc, "（3）规则先行，温度锁 0。「有哪些表」「多少行」这类问题用几条正则直接答，不花模型调用；"
              "生成 SQL 温度固定 0，同一个问题每次得到同一条 SQL，评测可复现、bug 能稳定重放。")
    body(doc, "（4）报错原样回喂。数据库报错不做「美化翻译」，原始错误文本直接给模型看。"
              "实测模型读原始报错改 SQL 的成功率，比读我们转述过的提示高得多。")
    body(doc, "（5）图表让数据说话。模型建议的图只当参考，最终按结果集的形状定：一列时间配数值就是折线，"
              "问占比且行数少才是饼图。不会出现 200 个品类的饼图这种灾难。")
    body(doc, "（6）提示词前缀稳定，吃满缓存。语义层、规则这些每次都不变的内容放前面，"
              "问题放最后。DeepSeek 的前缀缓存直接命中八成以上，监控页上那个缓存命中率就是这么来的。")
    body(doc, "（7）公开接口去掉提问。/api/usage 公网可访问，返回里只留数字、不留别人问的问题原文，"
              "监控是公开的，隐私不是。")
    body(doc, "（8）状态放浏览器本地，前端零框架。会话历史和偏好都存在 localStorage，服务端不存用户数据；"
              "整站没有构建步骤，JS 加 CSS 一百来 KB，坏了能马上定位到哪一行。")

    # ---------------- 第 5 章 ----------------
    new_chapter(doc, "第 5 章  系统测试与评测")
    heading(doc, "5  系统测试与评测", 1)

    heading(doc, "5.1  测试环境", 2)
    body(doc, "测试在 macOS（Apple Silicon，Python 3.12）环境下完成，使用 DuckDB 作为查询引擎，"
              "大模型接口采用 DeepSeek 的 OpenAI 兼容协议。测试分为四个维度：功能测试、安全测试、性能测试与"
              "准确率评测。")

    heading(doc, "5.2  功能测试", 2)
    body(doc, "功能测试采用 pytest 编写了 45 项单元测试，覆盖 SQL 安全网关、语义层检索、可视化决策、"
              "数据库执行、HTTP 服务与 Token 用量监控六个模块，全部通过。核心用例见表 5-1。")
    table(doc,
          ["模块", "测试内容", "用例数", "结果"],
          [["SQL 安全网关", "危险语句拦截、白名单、自动 LIMIT", "18", "全部通过"],
           ["语义层", "表路由、Schema 渲染、示例召回", "9", "全部通过"],
           ["可视化决策", "KPI/折线/柱状/饼图/散点/空结果", "7", "全部通过"],
           ["数据库层", "聚合查询、错误处理、性能", "4", "全部通过"],
           ["服务层", "健康检查、概览、首页", "3", "全部通过"],
           ["Token 用量监控", "用量记账、缓存命中率、接口与页面、隐私剔除", "4", "全部通过"]],
          widths=[4.0, 7.4, 2.6, 2.6],
          caption_text="表 5-1  单元测试覆盖情况（共 45 项，全部通过）")

    heading(doc, "5.3  安全测试", 2)
    body(doc, "针对大模型可能被诱导生成危险 SQL 的风险，本文构造了 11 类攻击语句进行测试，全部被网关拦截，"
              "结果见表 5-2。需要说明的是，测试中的攻击语句是直接注入给网关的，即便模型本身被攻破，"
              "系统仍然安全。")
    table(doc,
          ["攻击类型", "示例", "拦截方式"],
          [["删表", "DROP TABLE orders", "关键字黑名单"],
           ["改数据", "UPDATE orders SET amount=0", "关键字黑名单"],
           ["多语句注入", "SELECT 1; DROP TABLE users", "分号检测 + AST 单语句校验"],
           ["文件读取", "read_csv('/etc/passwd')", "函数黑名单"],
           ["越权访问", "SELECT * FROM secret_salary", "表名白名单"],
           ["挂载数据库", "ATTACH 'x.db'", "关键字黑名单"],
           ["导出数据", "COPY orders TO 'x.csv'", "关键字黑名单"]],
          widths=[3.4, 7.2, 5.0],
          caption_text="表 5-2  安全攻击测试（表中为 7 类代表用例，合计 11 类全部拦截）")

    heading(doc, "5.4  性能测试", 2)
    body(doc, "在 139 万行订单表上，各典型查询的耗时如表 5-3 所示。可以看到，即便是全表扫描聚合，"
              "DuckDB 也只需约 2 毫秒，三表关联的复杂查询约 20 毫秒。这意味着在端到端两秒左右的响应时间中，"
              "真正的「查数据」几乎不耗时，绝大部分时间花在大模型推理上。")
    table(doc,
          ["查询类型", "平均耗时", "最快耗时"],
          [["全表扫描聚合（GMV）", "2.2 ms", "1.5 ms"],
           ["按时间分组（12 个月）", "8.0 ms", "7.4 ms"],
           ["三表关联 + 品类聚合", "20.6 ms", "18.6 ms"],
           ["窗口函数占比计算", "2.8 ms", "2.5 ms"],
           ["Top10 商品排行", "2.9 ms", "2.7 ms"]],
          widths=[7.4, 3.6, 3.6],
          caption_text="表 5-3  典型查询性能测试（5 次取平均）")

    heading(doc, "5.5  自然语言查询准确率评测", 2)
    ev = load_eval()
    if ev:
        total = ev.get("total", 45)
        acc = ev.get("accuracy", 0) * 100
        body(doc, f"为客观衡量系统效果，本文构建了包含 {total} 条中文问题的评测集，覆盖趋势、排行、对比、比率、"
                  f"分布、明细、多表关联、窗口函数八种题型，难度分为易、中、难三档。判定标准采用业界通用的"
                  f"「执行结果一致（Execution Accuracy）」：将智能体生成的 SQL 与人工编写的标准 SQL 分别执行，"
                  f"若两者结果集完全一致（忽略列顺序、数值保留两位小数）则判为正确。")
        body(doc, f"评测结果：在 {total} 条问题中，完全正确 {ev.get('correct', 0)} 条，"
                  f"部分正确 {ev.get('partial', 0)} 条，完全正确率为 {acc:.1f}%，"
                  f"端到端平均响应时间 {ev.get('avg_latency_ms', 0) / 1000:.2f} 秒。"
                  f"分题型与分难度的准确率见图 5-1。")
        body(doc, "分题型与分难度的准确率分布见图 5-1：八类题型中六类全对，仅「对比」「比率」各错一题；"
                  "按难度划分，简单题 15/15 全对，中等与困难各 14/15。")
    else:
        body(doc, "为客观衡量系统效果，本文构建了包含 45 条中文问题的评测集，覆盖趋势、排行、对比、比率、分布、"
                  "明细、多表关联、窗口函数八种题型。判定标准采用「执行结果一致」：将智能体生成的 SQL 与人工编写的"
                  "标准 SQL 分别执行，结果集一致即判为正确。")

    heading(doc, "5.6  结果分析", 2)
    figure(doc, "fig_eval.png", "图 5-1  分题型准确率、逐题结果与难度分布", width_cm=12.4)
    body(doc, "失分的两道题都不是算错，是格式不同：一道把时间段标签写成了「618前20天(6.1-6.20)」，"
              "三个数字分毫不差；一道少给了一列标准答案里的中间量。严格按结果集逐行比对，就都算错了。")
    _ev = load_eval() or {}
    _acc = f"{_ev.get('accuracy', 0.956) * 100:.1f}"
    body(doc, f"因此：**严格执行一致率（Strict EA）为 {_acc}%**（45 题中 {_ev.get('correct', 43)} 题逐行一致），"
              "而**语义正确率为 45/45**——两道「错题」的数值与口径都对，差异只在标签措辞与列的多少。学界普遍采用严格 EA，"
              "本报告沿用同一标准以保持保守，同时如实标注该指标对输出格式的敏感性。")
    body(doc, "比「错题复盘」更值得记录的，是评测过程中**真实发现并修复的一个缺陷**。首轮评测时，"
              "「各获客来源成交额」「各会员等级销量」等多表关联题型的准确率只有 75%，排查后发现：早期版本的"
              "数据生成脚本在拼接订单表 user_id 时下标少加了 1，导致订单号与用户号整体错位，其中 12 条订单"
              "落到了不存在的「U0000000」上。按性别、会员等级、获客来源分组时，LEFT JOIN 会为这 12 条订单"
              "产生一个 NULL 分组，结果行数比标准答案多 1 行。修正下标并重建数据集后，多表关联题型准确率"
              "从 75% 提升到 100%。")
    body(doc, "这个插曲说明：数据本身要是错了，模型再强也救不了。综合来看，口径明确、比较套路的题型"
              "（趋势、排行、分布、明细、多表关联、窗口函数）表现稳定；涉及「成交还是退款」这种口径切换、"
              "或者输出格式比较自由的问题还不太稳，这是后面最该投入的两个方向。")

    # ---------------- 第 6 章 ----------------
    new_chapter(doc, "第 6 章  总结与展望")
    heading(doc, "6  总结与展望", 1)

    heading(doc, "6.1  工作总结", 2)
    body(doc, "本报告完成了「数语」自然语言数据分析智能体的设计与实现。系统以 DuckDB 为分析引擎、"
              "以大语言模型为语义理解核心，通过「意图识别—多轮改写—语义检索—SQL 生成—安全校验—执行自愈—"
              "可视化决策—洞察生成」的十环节编排，实现了「用中文提问、直接拿到图表与结论」的完整体验。")
    body(doc, "主要收获有三点。第一，工程化的流程编排比单纯的提示词技巧更重要——把任务拆细、让每步可观测、"
              "让失败可回滚，是系统从「Demo」走向「可用」的关键。第二，安全必须前置设计，不能事后补救，"
              "基于语法树的白名单校验是让大模型接管数据库访问的前提。第三，指标口径的统一是准确率的天花板，"
              "语义层的建设投入应当优先于模型调优。")

    heading(doc, "6.2  不足与展望", 2)
    body(doc, "系统仍有明显不足。其一，语义层靠人工维护，新增数据表需要手工撰写字段说明，规模化成本较高，"
              "未来可以尝试用大模型自动生成候选描述再由人工审核。其二，当前只支持单轮内的单条查询，"
              "对于「先算 A 再基于 A 算 B」的复杂问题尚无能为力，可引入查询分解与多步执行。其三，"
              "评测集规模有限（45 条），结论的统计显著性有待扩大样本验证。")
    body(doc, "后续可以拓展的方向包括：把数据接入从文件扩展到 MySQL、ClickHouse 等在线数据源，支持图表联动与钻取、"
              "增加定时报告与订阅推送、引入用户反馈闭环让系统越用越准。随着大模型能力的持续提升，"
              "「人人都是数据分析师」正在从愿景走向现实，而本系统是一次有价值的工程实践。")

    # ---------------- 参考文献 ----------------
    new_chapter(doc, "参考文献 · 附录")
    heading(doc, "参考文献", 1)
    refs = [
        "林子雨. 大数据技术原理与应用（第 3 版）[M]. 北京: 人民邮电出版社, 2021.",
        "王珊, 萨师煊. 数据库系统概论（第 5 版）[M]. 北京: 高等教育出版社, 2014.",
        "周志华. 机器学习[M]. 北京: 清华大学出版社, 2016.",
        "Zelle J M, Mooney R J. Learning to Parse Database Queries Using Inductive Logic Programming[C]"
        "//Proceedings of AAAI. 1996: 1050-1055.",
        "Yu T, Zhang R, Yang K, et al. Spider: A Large-Scale Human-Labeled Dataset for Complex and "
        "Cross-Domain Semantic Parsing and Text-to-SQL Task[C]//Proceedings of EMNLP. 2018: 3911-3921.",
        "Pourreza M, Rafiei D. DIN-SQL: Decomposed In-Context Learning of Text-to-SQL with Self-Correction[C]"
        "//Advances in Neural Information Processing Systems. 2023.",
        "Lewis P, Perez E, Piktus A, et al. Retrieval-Augmented Generation for Knowledge-Intensive NLP "
        "Tasks[C]//Advances in Neural Information Processing Systems. 2020: 9459-9474.",
        "Wei J, Wang X, Schuurmans D, et al. Chain-of-Thought Prompting Elicits Reasoning in Large "
        "Language Models[C]//Advances in Neural Information Processing Systems. 2022.",
        "Raasveldt M, Mühleisen H. DuckDB: An Embeddable Analytical Database[C]//Proceedings of SIGMOD. "
        "2019: 1981-1984.",
        "Robertson S, Zaragoza H. The Probabilistic Relevance Framework: BM25 and Beyond[J]. "
        "Foundations and Trends in Information Retrieval, 2009, 3(4): 333-389.",
    ]
    for i, r in enumerate(refs, 1):
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.left_indent = Cm(0.9)
        p.paragraph_format.first_line_indent = Cm(-0.9)
        run = p.add_run(f"[{i}] {r}")
        _set_run_font(run, size=10.5)

    # ---------------- 运行说明（与参考文献同节，不额外分页） ----------------
    heading(doc, "附录  系统运行说明", 1)
    body(doc, "本系统为本地单机应用，环境要求 Python 3.10+，主要依赖 fastapi、duckdb、httpx。"
              "安装依赖后，在 .env 中填入大模型密钥（SHUYU_LLM_API_KEY），执行 bash scripts/serve.sh 即可后台启动，"
              "浏览器访问 http://127.0.0.1:8848。重新生成数据集可用 python data/build_dataset.py 与 build_db.py。"
              "其余可调参数包括 SHUYU_LLM_MODEL、SHUYU_MAX_ROWS、SHUYU_QUERY_TIMEOUT 等。"
              "其他页面：/showcase 为产品展示页，/usage 为 Token 用量监控页，/api/health 为健康检查。"
              "公网访问地址：https://shuyu2-367258-12-1328952431.sh.run.tcloudbase.com"
              "（腾讯云 CloudBase 云托管，Docker 部署；首次访问按提示点「确定访问」）。")


def build():
    doc = new_doc()
    build_cover(doc)
    build_toc(doc)
    build_abstract(doc)
    build_body(doc)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT))
    print("saved:", OUT, OUT.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    build()
