#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把占位目录替换成「已填充」的真 TOC 域：静态条目 + 点线 + 页码。

两遍法：
  pass1 用占位页码 "00" 插入全部条目（行数与最终一致，版面稳定）；
  pass2 按排版模拟计算的标题起始页重写页码（不再改变行数，页码自洽）。
Word 打开即显示目录；需要时仍可右键「更新域」。

运行：../.venv/bin/python docs/fill_toc.py [docx路径]
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

DOC = Path(sys.argv[1]) if len(sys.argv) > 1 else (
    Path(__file__).resolve().parent / "大数据导论结课报告-数语.docx")

CN_BODY, CN_HEAD = "宋体", "黑体"
PAGE_H = 29.7 - 2.54 * 2
TAB_AT = Cm(15.2)


def _font(run, cn=CN_BODY, size=12, bold=False):
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    run.font.bold = bold
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    for tag in ("w:ascii", "w:hAnsi", "w:eastAsia"):
        rFonts.set(qn(tag), cn if tag == "w:eastAsia" else "Times New Roman")


def _fld(el_type, **attrs):
    el = OxmlElement(f"w:{el_type}")
    for k, v in attrs.items():
        el.set(qn(f"w:{k}"), v)
    return el


def find_toc_paragraph(doc):
    for p in doc.paragraphs:
        for it in p._p.iter(qn("w:instrText")):
            if it.text and "TOC" in it.text:
                return p
    return None


def _sect_breaks_page(child) -> bool:
    """sectPr 是否另起一页：type=continuous 不分页，其余（含缺省）分页。"""
    t = child.find(qn("w:type"))
    if t is not None and t.get(qn("w:val")) == "continuous":
        return False
    return True


def measure_pages(doc):
    """复用 estimate_pages 的模拟逻辑，返回每个标题的起始页。"""
    body = doc.element.body
    pages, used = 1, 0.0
    heads = []
    for child in body.iterchildren():
        tag = child.tag
        if tag == qn("w:p"):
            texts = "".join(t.text or "" for t in child.iter(qn("w:t")))
            style = ""
            pPr = child.find(qn("w:pPr"))
            if pPr is not None:
                ps = pPr.find(qn("w:pStyle"))
                if ps is not None:
                    style = ps.get(qn("w:val")) or ""
            n_img = len(list(child.iter(qn("w:drawing"))))
            img_h = 0.0
            for ext in child.iter(qn("wp:extent")):
                img_h = max(img_h, int(ext.get("cy")) / 360000)
            if n_img:
                used += img_h + 0.25
            elif not texts.strip():
                used += 0.15
            elif style == "Heading1":
                heads.append((1, texts.strip(), pages if used < 1.2 else pages + 1))
                used += 1.95
            elif style == "Heading2":
                heads.append((2, texts.strip(), pages if used < 1.2 else pages + 1))
                used += 1.50
            else:
                chars = len(texts)
                lines = max(1, -(-chars // 36))
                used += lines * 0.635 + 0.05
            while used > PAGE_H:
                pages += 1
                used -= PAGE_H
            if pPr is not None:
                sp = pPr.find(qn("w:sectPr"))
                if sp is not None and _sect_breaks_page(sp):
                    pages += 1
                    used = 0.0
        elif tag == qn("w:tbl"):
            used += len(child.findall(qn("w:tr"))) * 0.62 + 0.25
            while used > PAGE_H:
                pages += 1
                used -= PAGE_H
        elif tag == qn("w:sectPr"):
            if _sect_breaks_page(child):
                pages += 1
                used = 0.0
    return heads


def collect_headings(doc):
    out = []
    for p in doc.paragraphs:
        st = p.style.name if p.style else ""
        if st in ("Heading 1", "Heading 2") and p.text.strip():
            out.append((1 if st.endswith("1") else 2, p.text.strip()))
    return out


def build_entry_paras(doc, entries, pages_map):
    """entries: [(level,text)]；返回插入到占位段落后面的新段落列表。"""
    paras = []
    for i, (lv, text) in enumerate(entries):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.line_spacing = 1.4
        pf.space_after = Pt(0)
        pf.tab_stops.add_tab_stop(TAB_AT, WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        if lv == 2:
            pf.left_indent = Cm(0.74)
        r = p.add_run(text)
        _font(r, cn=CN_BODY, size=12 if lv == 1 else 11.5, bold=(lv == 1))
        r2 = p.add_run(f"\t{pages_map.get(text, '00')}")
        _font(r2, size=12 if lv == 1 else 11.5, bold=(lv == 1))
        paras.append(p)
    return paras


def wrap_field(paras_first, paras_last, instr=' TOC \\o "1-2" \\h \\z \\u '):
    """把域 begin/instr/separate 塞进首段开头，end 塞进末段末尾。"""
    p = paras_first
    r = p.add_run()
    r._r.append(_fld("fldChar", fldCharType="begin", dirty="true"))
    r2 = p.add_run()
    it = _fld("instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = instr
    r2._r.append(it)
    r3 = p.add_run()
    r3._r.append(_fld("fldChar", fldCharType="separate"))
    # 把 begin/instr/sep 移到段首
    for el in (r._r, r2._r, r3._r):
        el.getparent().remove(el)
    first_txt = p.runs[0]._r if p.runs else None
    if first_txt is not None:
        first_txt.addprevious(r._r)
        first_txt.addprevious(r2._r)
        first_txt.addprevious(r3._r)
    else:
        p._p.append(r._r); p._p.append(r2._r); p._p.append(r3._r)
    re = paras_last.add_run()
    re._r.append(_fld("fldChar", fldCharType="end"))


def move_paras_before(placeholder_p, new_paras):
    """把新建段落（当前在 body 末尾）移动到占位段落之前，然后删除占位段。"""
    anchor = placeholder_p._p
    for p in new_paras:
        el = p._p
        el.getparent().remove(el)
        anchor.addprevious(el)
    anchor.getparent().remove(anchor)


def run_pass(entries, pages_map):
    doc = Document(str(DOC))
    ph = find_toc_paragraph(doc)
    assert ph is not None, "找不到 TOC 占位域"
    paras = build_entry_paras(doc, entries, pages_map)
    wrap_field(paras[0], paras[-1])
    move_paras_before(ph, paras)
    doc.save(str(DOC))


def main():
    entries = collect_headings(Document(str(DOC)))
    print("headings:", len(entries))
    # pass1：占位页码（版面与最终一致）
    run_pass(entries, {})
    # 量页码：此时文档里已是静态条目
    doc2 = Document(str(DOC))
    heads = measure_pages(doc2)
    pages_map = {}
    for _, text, page in heads:
        pages_map.setdefault(text, page)
    print("pages sample:", list(pages_map.items())[:4])
    # pass2：把 "00" 重写为真实页码（只改文本，不动版面）
    doc3 = Document(str(DOC))
    changed = 0
    for p in doc3.paragraphs:
        if "\t00" in p.text:
            title = next((r.text for r in p.runs if r.text and not r.text.startswith("\t")), "")
            for r in reversed(p.runs):          # 页码 run 不一定是最后一个（域 end 字符在其后）
                if r.text.endswith("\t00"):
                    r.text = f"\t{pages_map.get(title, '00')}"
                    changed += 1
                    break
    doc3.save(str(DOC))
    print("fixed page numbers:", changed)


if __name__ == "__main__":
    main()
