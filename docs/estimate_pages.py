#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""估算 docx 渲染后的页数（按 A4 / 小四 / 1.5 倍行距的排版参数模拟）。"""
import sys
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn

PAGE_H = 29.7 - 2.54 * 2          # 正文可用高度 cm
TEXT_W = 21.0 - 3.0 - 2.6         # 正文可用宽度 cm
CM_PER_PT = 2.54 / 72


def para_info(p_el):
    texts = "".join(t.text or "" for t in p_el.iter(qn("w:t")))
    style = ""
    pPr = p_el.find(qn("w:pPr"))
    if pPr is not None:
        ps = pPr.find(qn("w:pStyle"))
        if ps is not None:
            style = ps.get(qn("w:val")) or ""
    n_img = len(list(p_el.iter(qn("w:drawing"))))
    img_h = 0.0
    for extent in p_el.iter(qn("wp:extent")):
        img_h = max(img_h, int(extent.get("cy")) / 360000)  # EMU -> cm
    return texts, style, n_img, img_h


def estimate(path):
    doc = Document(path)
    body = doc.element.body
    pages = 1
    used = 0.0
    log = []
    svg_ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

    for child in body.iterchildren():
        tag = child.tag
        if tag == svg_ns + "p":
            text, style, n_img, img_h = para_info(child)
            if n_img:
                h = img_h + 0.25
                used += h
                continue
            if not text.strip():
                used += 0.15
                continue
            if style == "Heading1":
                h = 1.95
            elif style == "Heading2":
                h = 1.50
            else:
                chars = len(text)
                lines = max(1, -(-chars // 36))
                h = lines * 0.635 + 0.05
                if chars < 48 and text.startswith("（"):
                    h = 0.635 + 0.05
            used += h
            while used > PAGE_H:
                pages += 1
                used -= PAGE_H
                log.append(f"  overflow -> page {pages}")
        elif tag == svg_ns + "tbl":
            rows = child.findall(qn("w:tr"))
            h = len(rows) * 0.62 + 0.25
            used += h
            while used > PAGE_H:
                pages += 1
                used -= PAGE_H
        elif tag == svg_ns + "sectPr":
            pages += 1
            used = 0.0
        if tag == svg_ns + "p":
            pPr = child.find(qn("w:pPr"))
            if pPr is not None and pPr.find(qn("w:sectPr")) is not None:
                pages += 1
                used = 0.0
    return pages, used


if __name__ == "__main__":
    p = sys.argv[1] if len(sys.argv) > 1 else str(
        Path(__file__).resolve().parent / "大数据导论结课报告-数语.docx")
    pages, used = estimate(p)
    print(f"文件：{Path(p).name}")
    print(f"估算总页数：约 {pages} 页（最后一页已用 {used:.1f}/{PAGE_H:.1f} cm）")
