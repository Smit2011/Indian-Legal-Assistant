"""
PDF Generator Module for Indian Legal Assistant
Generates professional legal documents in PDF format
"""
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from io import BytesIO
from datetime import datetime
from typing import Dict, List
import os
import re


def clean_text_for_pdf(text: str) -> str:
    """Clean text for PDF generation - remove markdown and special chars"""
    if not text:
        return ""
    # Remove markdown bold
    text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
    # Remove markdown italic
    text = re.sub(r'\*(.*?)\*', r'\1', text)
    # Remove markdown links
    text = re.sub(r'\[(.*?)\]\(.*?\)', r'\1', text)
    # Remove markdown headers
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
    # Replace special characters that might cause issues
    text = text.replace('\u2022', '-')  # bullet
    text = text.replace('\u2013', '-')  # en-dash
    text = text.replace('\u2014', '-')  # em-dash
    text = text.replace('\u201c', '"')  # left double quote
    text = text.replace('\u201d', '"')  # right double quote
    text = text.replace('\u2018', "'")  # left single quote
    text = text.replace('\u2019', "'")  # right single quote
    text = text.replace('\u2026', '...')  # ellipsis
    # Remove emoji and other non-BMP characters that Helvetica cannot render
    text = re.sub(r'[\U00010000-\U0010ffff]', '', text)
    # Remove zero-width and invisible Unicode chars
    text = re.sub(r'[\u200b-\u200f\u2028-\u202f\u2060\ufeff]', '', text)
    # Encode to latin-1 and back to strip remaining unrenderable chars
    try:
        text = text.encode('latin-1', errors='replace').decode('latin-1')
    except Exception:
        pass
    return text.strip()


def generate_legal_pdf(
    question: str,
    answer: str,
    sources: List[Dict],
    language: str = "english",
    summarized: bool = False
) -> BytesIO:
    """
    Generate a professional legal document PDF
    
    Args:
        question: The user's legal question
        answer: The AI-generated answer
        sources: List of source citations
        language: Output language
        summarized: Whether this is a summarized response
        
    Returns:
        BytesIO buffer containing the PDF
    """
    buffer = BytesIO()
    
    # Create document
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=2*cm,
        leftMargin=2*cm,
        topMargin=2*cm,
        bottomMargin=2*cm
    )
    
    # Styles
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        spaceAfter=20,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#1e3a5f')
    )
    
    header_style = ParagraphStyle(
        'CustomHeader',
        parent=styles['Heading2'],
        fontSize=14,
        spaceBefore=15,
        spaceAfter=10,
        textColor=colors.HexColor('#1e3a5f')
    )
    
    subheader_style = ParagraphStyle(
        'CustomSubHeader',
        parent=styles['Heading3'],
        fontSize=12,
        spaceBefore=10,
        spaceAfter=5,
        textColor=colors.HexColor('#2d5a87')
    )
    
    body_style = ParagraphStyle(
        'CustomBody',
        parent=styles['Normal'],
        fontSize=11,
        leading=16,
        alignment=TA_JUSTIFY,
        spaceAfter=10
    )
    
    question_style = ParagraphStyle(
        'QuestionStyle',
        parent=styles['Normal'],
        fontSize=12,
        leading=18,
        spaceBefore=10,
        spaceAfter=15
    )
    
    source_style = ParagraphStyle(
        'SourceStyle',
        parent=styles['Normal'],
        fontSize=10,
        leading=14,
        spaceAfter=5
    )
    
    footer_style = ParagraphStyle(
        'FooterStyle',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.grey,
        alignment=TA_CENTER
    )
    
    # Build document content
    story = []
    
    # Header with emblem-like styling (text instead of emoji to avoid black patches)
    emblem_style = ParagraphStyle(
        'Emblem', fontSize=14, alignment=TA_CENTER,
        textColor=colors.HexColor('#d4af37'), fontName='Helvetica-Bold'
    )
    story.append(Spacer(1, 5))
    story.append(Paragraph("~ SCALES OF JUSTICE ~", emblem_style))
    story.append(Spacer(1, 10))
    story.append(Paragraph("INDIAN LEGAL ASSISTANT", title_style))
    story.append(Paragraph("Legal Information Report", ParagraphStyle(
        'Subtitle', parent=styles['Normal'], fontSize=12, alignment=TA_CENTER, 
        textColor=colors.HexColor('#666666'), spaceAfter=10
    )))
    
    # Horizontal line
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#d4af37')))
    story.append(Spacer(1, 20))
    
    # Document metadata
    current_date = datetime.now().strftime("%B %d, %Y at %I:%M %p")
    lang_display = {"english": "English", "hindi": "Hindi (हिंदी)", "gujarati": "Gujarati (ગુજરાતી)"}.get(language, "English")
    
    metadata_data = [
        ["Date Generated:", current_date],
        ["Response Language:", lang_display],
        ["Response Type:", "Summary" if summarized else "Detailed Analysis"]
    ]
    
    metadata_table = Table(metadata_data, colWidths=[3*cm, 10*cm])
    metadata_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#1e3a5f')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(metadata_table)
    story.append(Spacer(1, 20))
    
    # Legal Query Section
    story.append(Paragraph("LEGAL QUERY", header_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#cccccc')))
    story.append(Spacer(1, 10))
    
    clean_question = clean_text_for_pdf(question)
    # Use a Table wrapper for question background to avoid black patches from backColor
    q_para = Paragraph(f'"{clean_question}"', question_style)
    q_table = Table([[q_para]], colWidths=[doc.width])
    q_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f0f4f8')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('TOPPADDING', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
        ('LEFTPADDING', (0, 0), (-1, -1), 12),
        ('RIGHTPADDING', (0, 0), (-1, -1), 12),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc')),
    ]))
    story.append(q_table)
    story.append(Spacer(1, 15))
    
    # Legal Opinion / Analysis Section
    story.append(Paragraph("LEGAL OPINION" if not summarized else "LEGAL SUMMARY", header_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#cccccc')))
    story.append(Spacer(1, 10))
    
    # Clean and format answer
    clean_answer = clean_text_for_pdf(answer)
    
    # Split answer into paragraphs
    paragraphs = clean_answer.split('\n\n')
    for para in paragraphs:
        para = para.strip()
        if para:
            # Handle bullet points
            if para.startswith('-') or para.startswith('•'):
                story.append(Paragraph(f"  {para}", body_style))
            else:
                story.append(Paragraph(para.replace('\n', '<br/>'), body_style))
    
    story.append(Spacer(1, 20))
    
    # Sources Section
    if sources:
        story.append(Paragraph("CITED LEGAL PROVISIONS", header_style))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#cccccc')))
        story.append(Spacer(1, 10))
        
        for i, source in enumerate(sources, 1):
            act = source.get('act', 'N/A')
            section = source.get('section', 'N/A')
            title = source.get('section_title', 'N/A')
            act_full = source.get('act_full_name', '')
            relevance = source.get('relevance_score', 0)
            
            story.append(Paragraph(f"<b>{i}. {act} - Section {section}</b>", subheader_style))
            story.append(Paragraph(f"<i>{title}</i>", source_style))
            story.append(Paragraph(f"Act: {act_full}", source_style))
            # Handle relevance score - could be 0-1 (similarity) or 0-2 (distance)
            if isinstance(relevance, (int, float)) and relevance > 0:
                if relevance <= 1:
                    score_pct = int(relevance * 100)
                else:
                    score_pct = max(0, int((1 - relevance / 2) * 100))
            else:
                score_pct = 0
            story.append(Paragraph(f"Relevance Score: {score_pct}%", source_style))
            story.append(Spacer(1, 10))
    
    story.append(Spacer(1, 30))
    
    # Disclaimer
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#d4af37')))
    story.append(Spacer(1, 10))
    
    disclaimer_style = ParagraphStyle(
        'Disclaimer',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#666666'),
        alignment=TA_JUSTIFY
    )
    
    disclaimer_text = (
        "<b>DISCLAIMER:</b> This document provides legal INFORMATION only, not legal ADVICE. "
        "The information contained herein is generated by an AI system based on publicly available "
        "Indian legal texts and may not be complete, accurate, or up-to-date. For specific legal "
        "matters, please consult a qualified legal professional. The creators of this system "
        "assume no liability for any actions taken based on this information."
    )
    d_para = Paragraph(disclaimer_text, disclaimer_style)
    d_table = Table([[d_para]], colWidths=[doc.width])
    d_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fff8e1')),
        ('TOPPADDING', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
        ('LEFTPADDING', (0, 0), (-1, -1), 12),
        ('RIGHTPADDING', (0, 0), (-1, -1), 12),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#e0d5a0')),
    ]))
    story.append(d_table)
    
    story.append(Spacer(1, 20))
    
    # Footer
    story.append(Paragraph(
        "Generated by Indian Legal Assistant | AI-Powered Legal Information System",
        footer_style
    ))
    story.append(Paragraph(
        f"Document ID: ILA-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        footer_style
    ))
    
    # Build PDF
    doc.build(story)
    
    buffer.seek(0)
    return buffer


if __name__ == "__main__":
    # Test PDF generation
    test_question = "What is the punishment for murder in India?"
    test_answer = """According to Section 302 of the Indian Penal Code (IPC), whoever commits murder shall be punished with:

- Death penalty, or
- Imprisonment for life, and
- Also liable to fine

This is stated explicitly in IPC Section 302. Additionally, if the person committing murder is already under a sentence of imprisonment for life, they shall be punished with death according to Section 303 of the IPC.

For more specific guidance on this topic, I recommend consulting a qualified criminal lawyer who can provide personalized legal advice based on your unique situation."""
    
    test_sources = [
        {
            "act": "IPC",
            "act_full_name": "Indian Penal Code, 1860",
            "section": "302",
            "section_title": "Punishment for murder",
            "relevance_score": 0.95
        },
        {
            "act": "IPC",
            "act_full_name": "Indian Penal Code, 1860",
            "section": "303",
            "section_title": "Punishment for murder by life-convict",
            "relevance_score": 0.87
        }
    ]
    
    pdf_buffer = generate_legal_pdf(test_question, test_answer, test_sources)
    
    # Save test PDF
    with open("test_legal_document.pdf", "wb") as f:
        f.write(pdf_buffer.getvalue())
    
    print("✅ Test PDF generated: test_legal_document.pdf")
