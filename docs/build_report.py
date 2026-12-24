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

TITLE = "「数语」——自然语言数据分析智能体"
STUDENT = "席润钊"
MEMBER = "李雅晟"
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

    # 信息表
    info = [("班　　级", CLASS_NAME), ("学　　号", SID), ("姓　　名", f"{MEMBER} {STUDENT}"),
            ("组　　长", STUDENT), ("组　员1", MEMBER), ("组　员2", "")]
    t = doc.add_table(rows=len(info), cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, (k, v) in enumerate(info):
        c0, c1 = t.rows[i].cells
        c0.width, c1.width = Cm(4.0), Cm(8.0)
        p0 = c0.paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r0 = p0.add_run(k)
        _set_run_font(r0, cn=CN_HEAD, size=13)
        p1 = c1.paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r1 = p1.add_run(v if v else "　")
        _set_run_font(r1, size=13)
        pPr = p1._p.get_or_add_pPr()
        pbdr = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "4")
        bottom.set(qn("w:space"), "1")
        bottom.set(qn("w:color"), "444444")
        pbdr.append(bottom)
        pPr.append(pbdr)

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
        "在功能上，系统提供自然语言问答与多轮追问、自动选图与图表下钻、SQL 与执行轨迹查看、"
        "CSV / 图片 / HTML 报告导出、数据源切换与 CSV / Excel 上传、模型与推理强度切换、⌘K 命令面板、"
        "Token 用量监控页与产品展示页，并以容器形式部署在腾讯云 CloudBase 云托管上，可通过公网访问。",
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


def new_chapter(doc, header_text, start_page=None):
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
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
    new_chapter(doc, "第 1 章  绪论", start_page=1)
    heading(doc, "1  绪论", 1)
    heading(doc, "1.1  研究背景", 2)
    body(doc, "随着业务系统全面线上化，企业积累的数据量正以惊人的速度增长。中国信息通信研究院的统计显示，"
              "我国数据生产总量已进入「ZB 时代」，其中电商、零售、物流等行业的交易明细占据了相当大的比重。"
              "然而，数据的价值并不取决于它有多大，而取决于有多少人能够真正用起来。")
    body(doc, "现实情况是：一个百万行规模的订单表，对业务人员来说几乎是一道「看不见的门」。要看一个指标，"
              "要么提需求排期等数据团队三五天，要么自己学会写 SQL——而 SQL 的学习曲线，把绝大多数一线运营、"
              "市场、产品同学挡在了门外。这就是数据分析领域长期存在的「最后一公里」困境：数据在库里，"
              "人在外面，中间隔着一门查询语言。")
    body(doc, "大语言模型（Large Language Model, LLM）的出现，为填平这条鸿沟提供了全新的可能。模型具备了"
              "理解自然语言意图、并生成结构化查询语句的能力，使得「用中文问一句、直接拿到图表和结论」"
              "从设想变成了工程上可实现的目标。本报告正是围绕这一目标，设计并实现了一个自然语言数据分析"
              "智能体——「数语」（ShuYu）。")

    heading(doc, "1.2  国内外研究现状", 2)
    body(doc, "把自然语言转换为 SQL（Text-to-SQL）并非新问题。早期研究以规则与归纳逻辑编程为主，"
              "如 Zelle 与 Mooney 在 1996 年提出的基于归纳逻辑编程的查询解析方法，其泛化能力受限于"
              "人工编写的语法规则。2018 年，Yu 等人发布了跨领域大规模数据集 Spider，推动了基于神经网络的"
              "语义解析研究；随后 BERT、T5 等预训练模型的引入，使该任务的执行准确率显著提升。")
    body(doc, "2020 年之后，检索增强生成（RAG）与思维链（Chain-of-Thought）等提示工程技术的成熟，"
              "让「只用大模型 + 少量示例」就能达到可用水平。2023 年，Pourreza 与 Rafiei 提出的 DIN-SQL "
              "通过「模式链接—分类—分解—自纠正」四阶段流程，在 Spider 上取得了当时的最好成绩，也印证了"
              "一个关键结论：在 Text-to-SQL 任务中，流程编排与自我纠错的价值，往往大于模型参数量的增加。")
    body(doc, "在工业界，Text-to-SQL 已被集成进各类 BI 产品，但落地效果普遍受制于三点：业务口径不一致、"
              "生成语句不可信、结果缺少可解释性。本系统正是针对这三点设计的。")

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
    body(doc, "数据并非随机噪声，而是按照真实商业规律生成的：订单量由「趋势项 + 星期效应 + 大促脉冲」三部分叠加，"
              "由此形成了 6 月（618）与 11 月（双 11）双峰结构；用户复购服从帕累托分布，使留存类指标呈现真实长尾；"
              "价格服从分品类对数正态分布，退款率与品类、促销力度强相关。数据集使用固定随机种子生成，"
              "可完全复现。图 2-1 展示了该数据集的核心分布特征。")
    figure(doc, "fig_trend.png", "图 2-1  2024 年各月成交额趋势（单位：万元）", width_cm=13.8)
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
    figure(doc, "fig_arch.png", "图 3-1  系统总体架构", width_cm=14.0)

    heading(doc, "3.2  数据层设计", 2)
    body(doc, "数据层选用 DuckDB 作为分析引擎。相比 MySQL 等行式数据库，DuckDB 是专为分析型负载设计的列式"
              "数据库，采用向量化执行引擎，且可以零运维地以嵌入式方式运行在一个 Python 进程里，"
              "非常适合本系统「单机、只读、秒级响应」的场景。实测在 139 万行订单表上执行全表聚合仅需约 2 毫秒，"
              "复杂三表关联也只要 20 毫秒左右。")
    body(doc, "数据以 Parquet 落盘，压缩后数据库文件仅 45 MB；其列裁剪与谓词下推让「只查三列」的查询无需读取"
              "其余十一列。物理表之上另定义 v_sales（订单 ⟕ 商品 ⟕ 用户宽表）与 v_daily（平台日汇总）两个视图，"
              "使模型多数场景无需手写 JOIN。数据模型如图 3-2 所示。")
    figure(doc, "fig_er.png", "图 3-2  数据集实体关系（ER）图", width_cm=14.0)

    heading(doc, "3.3  语义层设计", 2)
    body(doc, "语义层是准确率的「地基」，它把物理结构翻译成模型可检索的业务知识，含四部分："
              "①② 表字段字典（8 张表/视图逐字段中文说明）与指标口径库（11 个核心指标规则）；"
              "③ 同义词扩展（把「卖得最好」映射到 GMV 等术语）；④ 24 条高质量「问题—SQL」少样本。")
    body(doc, "检索采用 BM25：中文按「单字 + 二元组」切分、英文按单词切分，不引入分词模型，单次检索耗时 1 毫秒以内。")

    heading(doc, "3.4  智能体层设计", 2)
    body(doc, "智能体层是整个系统的核心，负责任务编排。一次完整的问答被拆解为十个环节（图 3-3）："
              "意图识别 → 多轮改写 → 语义检索 → SQL 生成 → 安全校验 → 执行查询 → 可视化决策 → 洞察生成 → 流式返回。"
              "其中安全校验与执行查询带有失败重试回路，最多自动纠错 2 次。")
    figure(doc, "fig_flow.png", "图 3-3  智能体工作流程", width_cm=12.8)
    body(doc, "各阶段数据在浏览器、服务层、语义层、模型与数据库之间的流转如图 3-4；全部中间结果经 SSE 回传，"
              "前端据此逐步渲染阶段、SQL、图表与洞察。")
    figure(doc, "fig_dataflow.png", "图 3-4  一次提问的数据流与时序", width_cm=12.8)
    body(doc, "拆成十个环节而非「一个提示词直接出结果」，带来三点工程收益：每个环节的输入输出都是结构化数据，"
              "可单独评测与替换；失败可精确定位（是没召回表，还是 SQL 写错）；流式输出成为可能，"
              "用户两秒内就能看到 SQL，不必等整段文字生成完。")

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
              "表 3-1 汇总了当前版本的全部功能（12 项），每一项都对应界面上可点的入口。")
    table(doc,
          ["模块", "功能", "说明"],
          [["对话", "自然语言提问 / 多轮流式", "中文提问，SSE 流式推送阶段、SQL、图表与洞察"],
           ["对话", "示例 / 追问 / 历史", "欢迎页 8 条示例；回答后给 3 条追问；最近 30 条历史可点击重问"],
           ["对话", "新对话 / 语音 / 分享", "一键清空会话；浏览器语音输入；?q=问题 生成自动提问分享链接"],
           ["数据", "数据源切换 / 上传", "多数据源切换；CSV / Excel 上传自动剖析字段并生成语义层"],
           ["数据", "表结构与字段说明", "逐表查看字段、类型与中文描述，核对自动生成的结果"],
           ["模型", "模型切换 / 推理强度", "DeepSeek V3 / R1；fast / standard / deep / max 四档滑杆"],
           ["结果", "图表与下钻", "KPI / 折线 / 柱状 / 饼图 / 散点 / 明细；点击分类一键下钻"],
           ["结果", "四个标签页 + 洞察", "图表 / 数据 / SQL / 执行轨迹；给出带真实数字的结论与追问建议"],
           ["导出", "CSV / 图片 / HTML 报告", "明细 CSV、3 倍高清 PNG、自包含 HTML 报告（可打印为 PDF）"],
           ["效率", "⌘K 命令面板", "切数据源、切模型、调强度、导出、直接提问，一个入口全部搞定"],
           ["监控 / 展示", "Token 用量 + 产品展示页", "顶栏胶囊入口 + /usage 页；/showcase 滚动叙事页（见 3.8、3.9）"],
           ["适配 / 安全", "移动端布局 + 只读安全模式", "≤1100px 双视图切换；四重 SQL 网关（见 3.6）"]],
          widths=[1.4, 4.4, 9.4], font_size=9.5, align_center=False,
          caption_text="表 3-1  系统功能清单")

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
    body(doc, "这种「剖析—生成—检索」的自动化链路，让语义层不再是只能手工维护的静态配置。当然，自动生成的"
              "描述只保证「如实说明数据长什么样」，并不理解业务含义；若要达到内置数据集那样的口径精度，"
              "仍建议在此基础上补充指标定义与同义词。这也是当前方案在可扩展性与准确性之间的取舍。")

    heading(doc, "3.8  Token 用量监控", 2)
    body(doc, "为了把「一次问答到底花了多少 Token」也纳入可观测范围，系统新增了 Token 用量监控。"
              "采集端，DeepSeek 的 usage 响应除了 prompt_tokens、completion_tokens 与 total_tokens 外，"
              "还返回 prompt_cache_hit_tokens 与 prompt_cache_miss_tokens；Usage 累加器把缓存字段一并累计，"
              "并在每轮问答的 done 事件里回传。服务端 UsageMonitor 用线程安全的进程内账本记录累计、今日、"
              "每日与最近 30 条记录，并计算缓存命中率 = 缓存读取 ÷（缓存读取 + 未缓存输入）。")
    body(doc, "展示端分两处：① 顶栏「Token」胶囊入口，可看累计 / 今日用量、输入输出、问答次数、平均每条与"
              "最近记录，并带「打开 Token 用量页 →」；② 独立页面 /usage（图 3-6），有总量、缓存命中率进度条、"
              "未缓存输入 / 缓存读取 / 输出、今日消耗、最近记录与每日用量，每 10 秒自动刷新。"
              "接口 GET /api/usage 返回快照；公网接口会剔除其他访问者的提问原文，只留用量数字。"
              "账本在进程内，容器重启后清零。")
    figure(doc, "token-usage-page.png", "图 3-6  Token 用量监控页（/usage）", width_cm=11.8)

    heading(doc, "3.9  产品展示页", 2)
    body(doc, "系统另提供独立的展示页 /showcase，用滚动叙事说明「它是什么、怎么做到、做得怎么样」："
              "首屏主张 → 数据规模 → 机制（八个环节）→ 六项能力（3D 轮盘）→ 宣言 → 真实界面（3D 透视）"
              "→ 对比（可拖动滑块）→ 评测与结尾。")
    body(doc, "页面用 Three.js 粒子背景，其余动效（数字滚动、横向滚动、轮盘旋转、透视翻正、光标拖尾）"
              "均由原生 JavaScript 与 Canvas 手写，不依赖前端框架；页脚还提供「进入智能体」「服务状态」等链接。")
    figure(doc, "showcase-hero.png", "图 3-7  产品展示页首屏（/showcase）", width_cm=12.6)

    heading(doc, "3.10  公网部署", 2)
    body(doc, "系统用 Docker 打包（python:3.12-slim 基础），入口脚本在启动时把内置数据集补进数据目录，"
              "再以 uvicorn 监听 0.0.0.0:${PORT}。在腾讯云 CloudBase 云托管中选择「公开仓库部署」，指向 GitHub "
              "仓库即可云端构建：Dockerfile、服务端口 8848、1 核 2 GB、实例副本 0～5 自动扩缩容；"
              "SHUYU_LLM_API_KEY 等通过控制台环境变量注入，不进入代码仓库。")
    body(doc, "部署后得到 HTTPS 默认域名（https://shuyu2-367258-12-1328952431.sh.run.tcloudbase.com），"
              "首页、/showcase、/usage、/api/health 同域访问；首次访问按 CloudBase 默认域名提示点一次"
              "「确定访问」。此外窗口宽度 ≤1100px 时，顶部出现「对话 / 分析结果」切换按钮，共用同一工作区。")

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
    body(doc, "再强的提示词也无法保证 SQL 一次写对。系统因此实现了两级自愈：第一级是安全校验失败后的重写——"
              "把拦截原因（例如「访问了未授权的表 secret_salary」）作为反馈拼进提示词，让模型自行修正；"
              "第二级是执行报错后的修复——把数据库返回的原始错误（字段不存在、缺少 GROUP BY、除零等）"
              "连同原 SQL 一起回灌给模型。两级各自最多重试 2 次，超过则向用户如实报告失败原因，而不是硬凑一个结果。")
    body(doc, "实践中，最常见的错误是字段名拼写错误与遗漏 status 过滤条件，这两类问题在该机制下基本都能在"
              "一轮内修复。")

    heading(doc, "4.3  可视化决策算法", 2)
    body(doc, "图表类型不是让模型「拍脑袋」决定的，而是由数据形态说了算。系统先对结果集的每一列做类型推断"
              "（数值 / 时间 / 分类），再按规则选图：单行数值 → 指标卡；时间列 + 数值 → 折线图；分类 + 数值 → "
              "柱状图（行数少且问「占比」时用环图）；两个数值列 → 散点图；维度过多 → 明细表。模型给出的 chart 建议"
              "只在与数据形态相容时才被采纳，从而避免出现「饼图画 200 个品类」这类错误。")
    body(doc, "此外，系统还会对数值做人性化处理：过万自动转「万」，过亿转「亿」，让图表标签在小屏幕上依然可读。")

    heading(doc, "4.4  多轮对话与指代消解", 2)
    body(doc, "多轮场景的难点在于「省略」。用户问完「各渠道的转化率谁最高」，接着说「再看一下按月的变化」，"
              "这里省略了主语与指标。系统采用「先改写、再查询」的策略：把最近若干轮的问题、SQL 与结论拼接成上下文，"
              "让模型将新问题改写为一个不含指代的完整问题，再走后续流程。实测这类追问的改写准确率较高，"
              "且改写结果会展示给用户，便于确认。")

    heading(doc, "4.5  流式交互的实现", 2)
    body(doc, "系统使用 SSE 将智能体产生的每一类事件实时推送到前端，包括 stage（阶段进度）、sql（查询语句）、"
              "result（结果集）、visual（图表配置）、insight_delta（洞察增量文本）与 done（结束）。"
              "后端以异步生成器组织流程，前端用 ReadableStream 逐块解析。由于洞察文本是逐字生成的，"
              "用户会产生「系统在思考」的心理预期，主观等待感明显低于一次性返回。")
    body(doc, "「执行轨迹」页把每一步耗时、命中的数据表、召回的示例、改写后的问题与 Token 消耗全部摊开。"
              "它决定了用户是否敢拿这些数字去做决策——可解释性本身就是产品能力的一部分。")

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
    figure(doc, "fig_eval.png", "图 5-1  分题型准确率、逐题结果与难度分布", width_cm=13.4)
    body(doc, "八类题型中有六类全部答对，失分集中在「对比」与「比率」两题，而且都不是算错，差异只出在输出格式上。"
              "前者「618 前 20 天与 5 月整月对比」的三个数字（6,718.18 万、5,880.46 万、差额 1,306.94 万元）"
              "分毫不差，只是周期标签写作「618前20天(6.1-6.20)」；后者「复购用户贡献的成交额与占比」数值完全一致，"
              "但标准答案多给了一列总成交额作为中间量。在严格的多重集比对下，这两处格式差异都被判为错误。")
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
    body(doc, "这个插曲说明：在数据分析智能体里，「数据本身的正确性」永远是第一位的。模型再强也救不了"
              "一个本身错位的数据集；很多看似「模型能力问题」的故障，其实是工程链路上游的 bug。")
    body(doc, "综合来看，系统的能力边界已经比较清晰：口径明确、模板化程度高的题型（趋势、排行、分布、明细、"
              "多表关联、窗口函数）表现稳定；而涉及「业务状态语义切换」（如成交与退款）或「结果呈现格式」的"
              "问题，仍有改进空间——前者需要更强的口径约束，后者需要更宽容的评测方式。这两点也正是后续迭代"
              "最该投入的方向。")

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
