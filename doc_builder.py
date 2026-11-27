from typing import Any
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor


def _parse_align(align_str: Any, default: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.LEFT) -> WD_ALIGN_PARAGRAPH:
    if not isinstance(align_str, str):
        return default
    val = align_str.strip().lower()
    if val in ("center", "centre"):
        return WD_ALIGN_PARAGRAPH.CENTER
    if val in ("right",):
        return WD_ALIGN_PARAGRAPH.RIGHT
    if val in ("justify", "both"):
        return WD_ALIGN_PARAGRAPH.JUSTIFY
    return WD_ALIGN_PARAGRAPH.LEFT


def _style_run(run, font_size: float = 11, bold: bool = False, italic: bool = False) -> None:
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(font_size)
    run.font.color.rgb = RGBColor(0, 0, 0)
    run.bold = bold
    run.italic = italic


def _format_paragraph(
    p,
    align: WD_ALIGN_PARAGRAPH,
    space_after: float = 3.5,
    line_spacing: float = 1.05,
) -> None:
    p.alignment = align
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = line_spacing


def _set_borderless_table(table) -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f"""
        <w:tblBorders {nsdecls('w')}>
            <w:top w:val="none" w:sz="0" w:space="0" w:color="auto"/>
            <w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>
            <w:bottom w:val="none" w:sz="0" w:space="0" w:color="auto"/>
            <w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>
            <w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/>
            <w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>
        </w:tblBorders>
        """
    )
    tblPr.append(borders)


def _add_lines_to_cell(cell, lines: Any, align: WD_ALIGN_PARAGRAPH, font_size: float = 10.5) -> None:
    if isinstance(lines, str):
        line_list = [lines]
    elif isinstance(lines, list):
        line_list = [str(x) for x in lines]
    else:
        line_list = []

    first_para = cell.paragraphs[0]
    for idx, raw_line in enumerate(line_list):
        text = raw_line.strip()
        if not text:
            continue
        p = first_para if idx == 0 else cell.add_paragraph()
        _format_paragraph(p, align=align, space_after=2, line_spacing=1.02)
        run = p.add_run(text)
        _style_run(run, font_size=font_size)


def build_docx_from_structure(data: dict[str, Any], output_path: str) -> None:
    doc = Document()

    # Компактні поля аркуша, щоб щільний документ вміщувався на 1 сторінку
    for section in doc.sections:
        section.top_margin = Cm(1.5)
        section.bottom_margin = Cm(1.5)
        section.left_margin = Cm(2.0)
        section.right_margin = Cm(1.5)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Times New Roman"
    normal_style.font.size = Pt(11)
    normal_style.font.color.rgb = RGBColor(0, 0, 0)

    title = data.get("title")
    if isinstance(title, str) and title.strip():
        p = doc.add_paragraph()
        _format_paragraph(p, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=5, line_spacing=1.05)
        run = p.add_run(title.strip().upper())
        _style_run(run, font_size=12.5, bold=True)

    blocks = data.get("blocks")
    if not isinstance(blocks, list):
        blocks = []

    for block in blocks:
        if not isinstance(block, dict):
            continue

        b_type = block.get("type", "paragraph")
        align = _parse_align(block.get("align"), WD_ALIGN_PARAGRAPH.LEFT)

        if b_type == "two_column":
            left_items = block.get("left", [])
            right_items = block.get("right", [])
            table = doc.add_table(rows=1, cols=2)
            _set_borderless_table(table)
            _add_lines_to_cell(
                table.cell(0, 0),
                left_items,
                align=_parse_align(block.get("left_align"), WD_ALIGN_PARAGRAPH.LEFT),
                font_size=10.5,
            )
            _add_lines_to_cell(
                table.cell(0, 1),
                right_items,
                align=_parse_align(block.get("right_align"), WD_ALIGN_PARAGRAPH.LEFT),
                font_size=10.5,
            )
            spacer = doc.add_paragraph()
            _format_paragraph(spacer, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=2, line_spacing=1.0)

        elif b_type == "heading":
            text = str(block.get("text", "")).strip()
            if text:
                p = doc.add_paragraph()
                heading_align = _parse_align(block.get("align"), WD_ALIGN_PARAGRAPH.CENTER)
                _format_paragraph(p, align=heading_align, space_after=4, line_spacing=1.05)
                run = p.add_run(text)
                _style_run(run, font_size=12, bold=True)

        elif b_type == "paragraph":
            text = str(block.get("text", "")).strip()
            if text:
                p = doc.add_paragraph()
                _format_paragraph(p, align=align, space_after=3.5, line_spacing=1.05)
                run = p.add_run(text)
                _style_run(
                    run,
                    font_size=11,
                    bold=bool(block.get("bold", False)),
                    italic=bool(block.get("italic", False)),
                )

        elif b_type == "bullet_list":
            items = block.get("items", [])
            if isinstance(items, list):
                for item in items:
                    item_text = str(item).strip()
                    if item_text:
                        p = doc.add_paragraph(style="List Bullet")
                        _format_paragraph(p, align=align, space_after=2.5, line_spacing=1.05)
                        run = p.add_run(item_text)
                        _style_run(run, font_size=11)

        elif b_type == "numbered_list":
            items = block.get("items", [])
            if isinstance(items, list):
                for item in items:
                    item_text = str(item).strip()
                    if item_text:
                        p = doc.add_paragraph(style="List Number")
                        _format_paragraph(p, align=align, space_after=2.5, line_spacing=1.05)
                        run = p.add_run(item_text)
                        _style_run(run, font_size=11)

        elif b_type == "table":
            rows = block.get("rows", [])
            if isinstance(rows, list) and rows:
                clean_rows = [
                    [str(cell).strip() for cell in row]
                    for row in rows
                    if isinstance(row, list) and len(row) > 0
                ]
                if clean_rows:
                    cols_count = max(len(r) for r in clean_rows)
                    table = doc.add_table(rows=len(clean_rows), cols=cols_count)
                    table.style = "Table Grid"
                    for r_idx, r_data in enumerate(clean_rows):
                        for c_idx in range(cols_count):
                            val = r_data[c_idx] if c_idx < len(r_data) else ""
                            cell_p = table.cell(r_idx, c_idx).paragraphs[0]
                            _format_paragraph(cell_p, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=1.5, line_spacing=1.02)
                            run = cell_p.add_run(val)
                            _style_run(run, font_size=10, bold=(r_idx == 0))

    doc.save(output_path)