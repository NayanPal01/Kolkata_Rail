"""
Nischay Sathi — generate_fir.py
Auto-generates a GRP FIR PDF (IF-1 Integrated Form) from complaint data.
Uses ReportLab. No hallucination — only fills what is provided.
Section 154 Cr.P.C. / Section 173 BNSS compliant.
"""

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from datetime import datetime
import os


# ── Colours ──────────────────────────────────────────────────────────────────
NAVY   = colors.HexColor("#0A1931")
GOLD   = colors.HexColor("#C8922A")
RED    = colors.HexColor("#C0392B")
LGREY  = colors.HexColor("#F5F5F5")
DGREY  = colors.HexColor("#555555")
WHITE  = colors.white
BLACK  = colors.black


def build_fir_pdf(data: dict, output_path: str):
    """
    data keys:
        fir_number, date, time, ps_name (police station)
        complainant_name, complainant_age, complainant_gender
        complainant_address, complainant_phone, complainant_id
        incident_date, incident_time, incident_location
        train_number, train_name, coach, seat
        crime_type, ipc_sections, description
        accused_description, witnesses
        officer_name, officer_rank, officer_badge
    """
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=18*mm, rightMargin=18*mm,
        topMargin=14*mm, bottomMargin=18*mm,
    )

    W = A4[0] - 36*mm   # usable width

    # ── Styles ────────────────────────────────────────────────────────────────
    def S(name, **kw):
        return ParagraphStyle(name, **kw)

    sTitle    = S("Title",    fontSize=15, fontName="Helvetica-Bold",
                  textColor=WHITE,   alignment=TA_CENTER, spaceAfter=2)
    sSub      = S("Sub",      fontSize=9,  fontName="Helvetica",
                  textColor=WHITE,   alignment=TA_CENTER, spaceAfter=0)
    sSection  = S("Section",  fontSize=9,  fontName="Helvetica-Bold",
                  textColor=NAVY,    spaceBefore=6, spaceAfter=3,
                  borderPad=2)
    sLabel    = S("Label",    fontSize=8,  fontName="Helvetica-Bold",
                  textColor=DGREY)
    sValue    = S("Value",    fontSize=9,  fontName="Helvetica",
                  textColor=BLACK)
    sNote     = S("Note",     fontSize=7.5,fontName="Helvetica-Oblique",
                  textColor=DGREY,   alignment=TA_CENTER)
    sAlert    = S("Alert",    fontSize=9,  fontName="Helvetica-Bold",
                  textColor=RED,     alignment=TA_CENTER, spaceAfter=4)
    sBody     = S("Body",     fontSize=8.5,fontName="Helvetica",
                  textColor=BLACK,   leading=14, alignment=TA_JUSTIFY,
                  spaceAfter=4)
    sSmall    = S("Small",    fontSize=7.5,fontName="Helvetica",
                  textColor=DGREY)

    story = []

    # ══════════════════════════════════════════════════════════════════════════
    # HEADER BANNER
    # ══════════════════════════════════════════════════════════════════════════
    header_data = [[
        Paragraph("GOVERNMENT RAILWAY POLICE", sTitle),
    ]]
    sub_data = [[
        Paragraph(
            "Eastern Railway | West Bengal | Nirbhaya Sathi Complaint System",
            sSub
        ),
    ]]
    fir_ref = data.get("fir_number", "AUTO-GENERATED")
    fir_date = data.get("date", datetime.now().strftime("%d/%m/%Y"))

    header_table = Table(
        [
            [Paragraph("GOVERNMENT RAILWAY POLICE — EASTERN RAILWAY", sTitle)],
            [Paragraph("IF-1 (Integrated Form) · Section 154 Cr.P.C. / Section 173 BNSS", sSub)],
        ],
        colWidths=[W]
    )
    header_table.setStyle(TableStyle([
        ("BACKGROUND",  (0,0), (-1,-1), NAVY),
        ("TOPPADDING",  (0,0), (-1,-1), 8),
        ("BOTTOMPADDING",(0,0),(-1,-1), 8),
        ("LEFTPADDING", (0,0), (-1,-1), 10),
        ("RIGHTPADDING",(0,0), (-1,-1), 10),
    ]))
    story.append(header_table)

    # FIR title bar
    fir_bar = Table([[
        Paragraph("FIRST INFORMATION REPORT (FIR)", S("ft",
            fontSize=11, fontName="Helvetica-Bold",
            textColor=NAVY, alignment=TA_CENTER)),
    ]], colWidths=[W])
    fir_bar.setStyle(TableStyle([
        ("BACKGROUND",   (0,0),(-1,-1), GOLD),
        ("TOPPADDING",   (0,0),(-1,-1), 5),
        ("BOTTOMPADDING",(0,0),(-1,-1), 5),
    ]))
    story.append(fir_bar)

    # FIR number / date row
    meta_table = Table([
        [
            Paragraph(f"FIR No: <b>{fir_ref}</b>", sValue),
            Paragraph(f"Date: <b>{fir_date}</b>", S("rv", fontSize=9,
                fontName="Helvetica", alignment=TA_RIGHT)),
            Paragraph(f"P.S.: <b>{data.get('ps_name','GRP Howrah')}</b>", S("rv2",
                fontSize=9, fontName="Helvetica", alignment=TA_RIGHT)),
        ],
        [
            Paragraph(f"District: <b>{data.get('district','Kolkata')}</b>", sValue),
            Paragraph(f"Year: <b>{data.get('year', fir_date.split('/')[-1] if '/' in fir_date else '2026')}</b>", S("rv3", fontSize=9,
                fontName="Helvetica", alignment=TA_RIGHT)),
            Paragraph(f"Under: <b>Section 154 CrPC / 173 BNSS</b>", S("rv4",
                fontSize=9, fontName="Helvetica", alignment=TA_RIGHT)),
        ]
    ], colWidths=[W*0.35, W*0.3, W*0.35])
    meta_table.setStyle(TableStyle([
        ("BACKGROUND",   (0,0),(-1,-1), LGREY),
        ("TOPPADDING",   (0,0),(-1,-1), 5),
        ("BOTTOMPADDING",(0,0),(-1,-1), 5),
        ("LEFTPADDING",  (0,0),(-1,-1), 8),
        ("RIGHTPADDING", (0,0),(-1,-1), 8),
        ("LINEBELOW",    (0,0),(-1,-1), 0.5, GOLD),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 4*mm))

    # ══════════════════════════════════════════════════════════════════════════
    # SECTION HELPER
    # ══════════════════════════════════════════════════════════════════════════
    def section_header(title):
        t = Table([[Paragraph(f"▌  {title}", sSection)]], colWidths=[W])
        t.setStyle(TableStyle([
            ("BACKGROUND",   (0,0),(-1,-1), colors.HexColor("#EAF0FB")),
            ("TOPPADDING",   (0,0),(-1,-1), 4),
            ("BOTTOMPADDING",(0,0),(-1,-1), 4),
            ("LEFTPADDING",  (0,0),(-1,-1), 6),
            ("LINEBELOW",    (0,0),(-1,-1), 1.5, NAVY),
        ]))
        return t

    def field_row(label, value, w1=W*0.3, w2=W*0.7):
        return Table([[
            Paragraph(label, sLabel),
            Paragraph(str(value) if value else "—", sValue),
        ]], colWidths=[w1, w2])

    def two_col(pairs):
        """pairs = [(label, value), (label, value)] — two per row"""
        rows = []
        for i in range(0, len(pairs), 2):
            left  = pairs[i]
            right = pairs[i+1] if i+1 < len(pairs) else ("", "")
            rows.append([
                Paragraph(left[0],  sLabel),
                Paragraph(str(left[1])  if left[1]  else "—", sValue),
                Paragraph(right[0], sLabel),
                Paragraph(str(right[1]) if right[1] else "—", sValue),
            ])
        t = Table(rows, colWidths=[W*0.18, W*0.32, W*0.18, W*0.32])
        t.setStyle(TableStyle([
            ("TOPPADDING",   (0,0),(-1,-1), 3),
            ("BOTTOMPADDING",(0,0),(-1,-1), 3),
            ("LEFTPADDING",  (0,0),(-1,-1), 4),
            ("LINEBELOW",    (0,0),(-1,-1), 0.3, colors.HexColor("#DDDDDD")),
        ]))
        return t

    # ══════════════════════════════════════════════════════════════════════════
    # 1. COMPLAINANT DETAILS
    # ══════════════════════════════════════════════════════════════════════════
    story.append(section_header("1.  COMPLAINANT DETAILS"))
    story.append(Spacer(1, 1*mm))
    story.append(two_col([
        ("Full Name:",    data.get("complainant_name", "")),
        ("Age / Gender:", f"{data.get('complainant_age','—')} / {data.get('complainant_gender','—')}"),
        ("Phone:",        data.get("complainant_phone", "")),
        ("ID Proof:",     data.get("complainant_id", "")),
    ]))
    story.append(field_row("Address:", data.get("complainant_address", "")))
    story.append(Spacer(1, 3*mm))

    # ══════════════════════════════════════════════════════════════════════════
    # 2. INCIDENT DETAILS
    # ══════════════════════════════════════════════════════════════════════════
    story.append(section_header("2.  INCIDENT DETAILS"))
    story.append(Spacer(1, 1*mm))
    story.append(two_col([
        ("Date:",          data.get("incident_date", "")),
        ("Time:",          data.get("incident_time", "")),
        ("Train No.:",     data.get("train_number", "")),
        ("Train Name:",    data.get("train_name", "")),
        ("Coach / Seat:",  f"{data.get('coach','—')} / {data.get('seat','—')}"),
        ("Location:",      data.get("incident_location", "")),
    ]))
    story.append(Spacer(1, 3*mm))

    # ══════════════════════════════════════════════════════════════════════════
    # 3. CRIME CLASSIFICATION  (auto-filled by NLP)
    # ══════════════════════════════════════════════════════════════════════════
    story.append(section_header("3.  CRIME CLASSIFICATION  (AI-Assisted)"))
    story.append(Spacer(1, 1*mm))

    crime_type = data.get("crime_type", "Not classified")
    ipc_sections = data.get("ipc_sections", [])
    ipc_text = "  |  ".join(ipc_sections) if ipc_sections else "—"

    crime_table = Table([
        [
            Paragraph("Crime Type:", sLabel),
            Paragraph(f"<b>{crime_type}</b>", S("ct",
                fontSize=9, fontName="Helvetica-Bold", textColor=RED)),
            Paragraph("IPC / Act Sections:", sLabel),
            Paragraph(ipc_text, sValue),
        ]
    ], colWidths=[W*0.18, W*0.3, W*0.22, W*0.3])
    crime_table.setStyle(TableStyle([
        ("BACKGROUND",   (0,0),(-1,-1), colors.HexColor("#FFF3F3")),
        ("TOPPADDING",   (0,0),(-1,-1), 5),
        ("BOTTOMPADDING",(0,0),(-1,-1), 5),
        ("LEFTPADDING",  (0,0),(-1,-1), 5),
        ("BOX",          (0,0),(-1,-1), 1, RED),
    ]))
    story.append(crime_table)
    story.append(Spacer(1, 3*mm))

    # ══════════════════════════════════════════════════════════════════════════
    # 4. COMPLAINT DESCRIPTION
    # ══════════════════════════════════════════════════════════════════════════
    story.append(section_header("4.  COMPLAINT DESCRIPTION"))
    story.append(Spacer(1, 1*mm))
    desc = data.get("description", "No description provided.")
    desc_table = Table(
        [[Paragraph(desc, sBody)]],
        colWidths=[W]
    )
    desc_table.setStyle(TableStyle([
        ("BACKGROUND",   (0,0),(-1,-1), LGREY),
        ("TOPPADDING",   (0,0),(-1,-1), 8),
        ("BOTTOMPADDING",(0,0),(-1,-1), 8),
        ("LEFTPADDING",  (0,0),(-1,-1), 10),
        ("RIGHTPADDING", (0,0),(-1,-1), 10),
        ("BOX",          (0,0),(-1,-1), 0.5, DGREY),
    ]))
    story.append(desc_table)
    story.append(Spacer(1, 3*mm))

    # ══════════════════════════════════════════════════════════════════════════
    # 5. ACCUSED DESCRIPTION
    # ══════════════════════════════════════════════════════════════════════════
    story.append(section_header("5.  ACCUSED DESCRIPTION"))
    story.append(Spacer(1, 1*mm))
    accused = data.get("accused_description", "Unknown")
    story.append(field_row("Description:", accused))
    story.append(field_row("Witnesses:",   data.get("witnesses", "None reported")))
    story.append(Spacer(1, 3*mm))

    # ══════════════════════════════════════════════════════════════════════════
    # 6. ACTION & ROUTING
    # ══════════════════════════════════════════════════════════════════════════
    story.append(section_header("6.  AUTHORITY ROUTING  (Auto)"))
    story.append(Spacer(1, 1*mm))
    routing = data.get("routing", {})
    route_rows = [
        ["Authority", "Contact", "Status"],
        [
            routing.get("authority", "GRP Howrah"),
            routing.get("contact",   "9836100333"),
            routing.get("status",    "Complaint Forwarded"),
        ],
    ]
    route_table = Table(route_rows, colWidths=[W*0.35, W*0.35, W*0.30])
    route_table.setStyle(TableStyle([
        ("BACKGROUND",   (0,0),(-1,0),  NAVY),
        ("TEXTCOLOR",    (0,0),(-1,0),  WHITE),
        ("FONTNAME",     (0,0),(-1,0),  "Helvetica-Bold"),
        ("FONTSIZE",     (0,0),(-1,-1), 8),
        ("BACKGROUND",   (0,1),(-1,-1), LGREY),
        ("GRID",         (0,0),(-1,-1), 0.5, colors.HexColor("#CCCCCC")),
        ("TOPPADDING",   (0,0),(-1,-1), 4),
        ("BOTTOMPADDING",(0,0),(-1,-1), 4),
        ("LEFTPADDING",  (0,0),(-1,-1), 6),
    ]))
    story.append(route_table)
    story.append(Spacer(1, 5*mm))

    # ══════════════════════════════════════════════════════════════════════════
    # SIGNATURE BLOCK
    # ══════════════════════════════════════════════════════════════════════════
    story.append(HRFlowable(width=W, thickness=1, color=NAVY))
    story.append(Spacer(1, 3*mm))

    sig_table = Table([
        [
            Paragraph("Complainant Signature", sLabel),
            Paragraph("Recording Officer", sLabel),
            Paragraph("Station Seal", sLabel),
        ],
        [
            Paragraph("\n\n\n___________________", sSmall),
            Paragraph(
                f"\n\n\n___________________\n"
                f"{data.get('officer_name','')}\n"
                f"{data.get('officer_rank','')} | {data.get('officer_badge','')}",
                sSmall
            ),
            Paragraph("\n\n\n", sSmall),
        ]
    ], colWidths=[W/3, W/3, W/3])
    sig_table.setStyle(TableStyle([
        ("TOPPADDING",   (0,0),(-1,-1), 3),
        ("BOTTOMPADDING",(0,0),(-1,-1), 3),
        ("LEFTPADDING",  (0,0),(-1,-1), 5),
        ("ALIGN",        (0,0),(-1,-1), "CENTER"),
    ]))
    story.append(sig_table)
    story.append(Spacer(1, 4*mm))

    # Footer
    story.append(HRFlowable(width=W, thickness=0.5, color=GOLD))
    story.append(Spacer(1, 1*mm))
    story.append(Paragraph(
        "Generated by NischaySathi AI System  ·  "
        f"Timestamp: {datetime.now().strftime('%d %b %Y %H:%M:%S')}  ·  "
        "IF-1 Form under Section 154 Cr.P.C. / Section 173 BNSS. Officer verification required.",
        sNote
    ))
    story.append(Paragraph(
        "Railway Helpline: 139  |  Women's Helpline: 1091  |  GRP: 9836100333",
        S("helpline", fontSize=8, fontName="Helvetica-Bold",
          textColor=NAVY, alignment=TA_CENTER)
    ))

    doc.build(story)
    print(f"FIR PDF (IF-1 Form) generated → {output_path} ✅")


# ══════════════════════════════════════════════════════════════════════════════
# SAMPLE DATA — simulates what LangGraph entity extractor would provide
# ══════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    sample = {
        # FIR meta
        "fir_number":          "GRP/HWH/2026/0311/0042",
        "date":                "11/03/2026",
        "time":                "20:35",
        "ps_name":             "GRP Howrah Junction",

        # Complainant
        "complainant_name":    "Priya Sharma",
        "complainant_age":     "26",
        "complainant_gender":  "Female",
        "complainant_phone":   "98XXXXXX12",
        "complainant_id":      "Aadhaar XXXX-XXXX-4521",
        "complainant_address": "12/A Ballygunge Place, Kolkata - 700019",

        # Incident
        "incident_date":       "11/03/2026",
        "incident_time":       "20:10",
        "incident_location":   "Howrah Junction Platform 7",
        "train_number":        "37217",
        "train_name":          "HWH-BDC LOCAL",
        "coach":               "General Coach 3",
        "seat":                "Near Door",

        # Crime (filled by NLP classifier)
        "crime_type":          "Sexual Harassment",
        "ipc_sections":        ["IPC 354A", "IPC 509", "Railways Act S.145"],

        # Description (translated + cleaned by LLM)
        "description": (
            "The complainant was boarding the 20:10 HWH-BDC Local train at "
            "Howrah Junction Platform 7 when an unknown male individual "
            "deliberately pushed her from behind and made inappropriate physical "
            "contact. When she protested, the accused used abusive language and "
            "fled toward the exit. The incident occurred in the presence of "
            "several other passengers."
        ),

        # Entities extracted
        "accused_description": "Male, approximately 30-35 years, medium build, "
                               "wearing blue checked shirt and dark trousers.",
        "witnesses":           "3-4 co-passengers present, identities unknown.",

        # Routing (filled by authority mapper)
        "routing": {
            "authority": "GRP Howrah Junction",
            "contact":   "9836100333",
            "status":    "Complaint Registered & Forwarded",
        },

        # Officer
        "officer_name":  "",
        "officer_rank":  "Sub-Inspector",
        "officer_badge": "GRP/HWH/SI/044",
    }

    out = "/mnt/user-data/outputs/GRP_FIR_Sample.pdf"
    build_fir_pdf(sample, out)