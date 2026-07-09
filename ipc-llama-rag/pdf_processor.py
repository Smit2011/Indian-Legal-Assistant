"""
PDF Document Processor for Indian Legal Assistant
Extracts legal sections from uploaded PDF documents, structures them into
searchable JSON data, and indexes them for RAG retrieval.
"""
import re
import json
import uuid
import os
import ollama
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from PyPDF2 import PdfReader
from sentence_transformers import SentenceTransformer

from config import (
    BASE_DIR, DATA_DIR, EMBEDDING_MODEL_NAME, OLLAMA_MODEL, LAW_ACTS
)

# ── Predefined Act Keywords → act_code mapping ──
ACT_KEYWORDS = {
    "Code of Criminal Procedure, 1973": "crpc",
    "Criminal Procedure Code, 1973": "crpc",
    "Indian Penal Code, 1860": "ipc",
    "Civil Procedure Code, 1908": "cpc",
    "Code of Civil Procedure, 1908": "cpc",
    "Hindu Marriage Act, 1955": "hma",
    "Indian Divorce Act, 1869": "ida",
    "Indian Evidence Act, 1872": "iea",
    "Negotiable Instruments Act, 1881": "nia",
    "Motor Vehicles Act, 1988": "mva",
}

# Path to store uploaded document data
NEW_DATA_FILE = DATA_DIR / "new_data.json"
UPLOADS_DIR = BASE_DIR / "uploads"
UPLOADS_DIR.mkdir(exist_ok=True)


# ─────────────────────────────────────────
#  1. PDF TEXT EXTRACTION
# ─────────────────────────────────────────

def extract_text_from_pdf(pdf_path: str) -> str:
    """Extract all readable text from a PDF file."""
    reader = PdfReader(pdf_path)
    pages = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            pages.append(text.strip())
    return "\n\n".join(pages)


def extract_text_from_bytes(pdf_bytes: bytes, filename: str = "upload.pdf") -> str:
    """Extract text from in-memory PDF bytes."""
    import io
    reader = PdfReader(io.BytesIO(pdf_bytes))
    pages = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            pages.append(text.strip())
    return "\n\n".join(pages)


# ─────────────────────────────────────────
#  2. ACT DETECTION
# ─────────────────────────────────────────

def detect_act_from_text(text: str) -> Tuple[str, str, str]:
    """
    Detect act name, act code, and year from extracted text.

    Returns:
        (act_name, act_code, year)
    """
    first_chunk = text[:3000].upper()

    # Try matching known acts
    for full_name, code in ACT_KEYWORDS.items():
        if full_name.upper() in first_chunk or full_name.split(",")[0].upper() in first_chunk:
            year_match = re.search(r'\b(1[89]\d{2}|20\d{2})\b', full_name)
            year = year_match.group(1) if year_match else ""
            return full_name, code, year

    # Broader keyword detection
    keyword_map = {
        "PENAL CODE": ("Indian Penal Code, 1860", "ipc", "1860"),
        "CRIMINAL PROCEDURE": ("Code of Criminal Procedure, 1973", "crpc", "1973"),
        "CIVIL PROCEDURE": ("Civil Procedure Code, 1908", "cpc", "1908"),
        "EVIDENCE ACT": ("Indian Evidence Act, 1872", "iea", "1872"),
        "HINDU MARRIAGE": ("Hindu Marriage Act, 1955", "hma", "1955"),
        "DIVORCE ACT": ("Indian Divorce Act, 1869", "ida", "1869"),
        "NEGOTIABLE INSTRUMENT": ("Negotiable Instruments Act, 1881", "nia", "1881"),
        "MOTOR VEHICLE": ("Motor Vehicles Act, 1988", "mva", "1988"),
    }
    for kw, (act_name, code, year) in keyword_map.items():
        if kw in first_chunk:
            return act_name, code, year

    # No known act matched → use LLM to detect act name
    return _detect_act_with_llm(text[:2000])


def _detect_act_with_llm(text_chunk: str) -> Tuple[str, str, str]:
    """Use LLM to identify the act name, generate a code, and find the year."""
    try:
        response = ollama.chat(
            model=OLLAMA_MODEL,
            messages=[{
                "role": "user",
                "content": f"""Analyze this legal document excerpt and identify:
1. The full official name of the legal act (e.g., "Information Technology Act, 2000")
2. A short code (2-5 lowercase letters, e.g., "ita")
3. The year of the act

Reply in EXACTLY this JSON format and nothing else:
{{"act_name": "...", "act_code": "...", "year": "..."}}

Document excerpt:
{text_chunk[:1500]}"""
            }]
        )
        content = response["message"]["content"]
        # Extract JSON from response
        json_match = re.search(r'\{[^}]+\}', content)
        if json_match:
            info = json.loads(json_match.group())
            act_name = info.get("act_name", "Unknown Act")
            act_code = info.get("act_code", "unk").lower().replace(" ", "")[:8]
            year = str(info.get("year", ""))
            return act_name, act_code, year
    except Exception as e:
        print(f"⚠️ LLM act detection failed: {e}")

    return "Unknown Act", "unk", ""


# ─────────────────────────────────────────
#  3. SECTION PARSING
# ─────────────────────────────────────────

def parse_sections_from_text(text: str, act_name: str, act_code: str, year: str) -> List[Dict]:
    """
    Parse legal text into structured sections.
    Uses regex to detect Chapter/Section patterns common in Indian legal documents.
    Falls back to LLM-based parsing for unstructured documents.
    """
    sections = []
    current_chapter = ""
    current_chapter_num = ""

    # ── Detect chapter headings ──
    chapter_pattern = re.compile(
        r'(?:CHAPTER|Chapter)\s+([IVXLCDM\d]+)[.\s\-:]*(.+?)(?:\n|$)',
        re.IGNORECASE
    )

    # ── Detect section headings ──
    # Matches patterns like: "Section 302.", "302.", "Section 302 -", "S. 302"
    section_pattern = re.compile(
        r'(?:Section|Sec\.?|S\.?)\s*(\d+[A-Za-z]*)[\s.\-:]+(.+?)(?:\n|$)',
        re.IGNORECASE
    )

    # Also try numbered patterns like "302. Murder"
    numbered_pattern = re.compile(
        r'^(\d+[A-Za-z]*)[\s.\-]+([A-Z][^\n]{3,80})$',
        re.MULTILINE
    )

    # Split text into lines for processing
    lines = text.split('\n')
    i = 0

    while i < len(lines):
        line = lines[i].strip()

        # Check for chapter heading
        ch_match = chapter_pattern.match(line)
        if ch_match:
            current_chapter_num = ch_match.group(1).strip()
            current_chapter = ch_match.group(2).strip()
            i += 1
            continue

        # Check for section heading
        sec_match = section_pattern.match(line)
        if not sec_match:
            sec_match = numbered_pattern.match(line)

        if sec_match:
            sec_num = sec_match.group(1).strip()
            sec_title = sec_match.group(2).strip()

            # Collect section description (all text until next section or chapter)
            desc_lines = []
            i += 1
            while i < len(lines):
                next_line = lines[i].strip()
                if not next_line:
                    desc_lines.append("")
                    i += 1
                    continue
                if chapter_pattern.match(next_line):
                    break
                if section_pattern.match(next_line) or numbered_pattern.match(next_line):
                    break
                desc_lines.append(next_line)
                i += 1

            desc = "\n".join(desc_lines).strip()
            if not desc:
                desc = sec_title  # Use title as desc if no body found

            sections.append({
                "act_name": act_name,
                "act_code": act_code,
                "year": year,
                "chapter": current_chapter_num,
                "chapter_title": current_chapter,
                "section": sec_num,
                "section_title": sec_title,
                "section_desc": desc
            })
            continue

        i += 1

    # If regex found very few sections, fall back to LLM parsing
    if len(sections) < 2:
        print(f"ℹ️ Regex found {len(sections)} sections — using LLM-based parsing...")
        llm_sections = _parse_sections_with_llm(text, act_name, act_code, year)
        if llm_sections:
            return llm_sections

    # If still nothing, treat entire document as a single section
    if not sections:
        sections.append({
            "act_name": act_name,
            "act_code": act_code,
            "year": year,
            "chapter": "",
            "chapter_title": "",
            "section": "1",
            "section_title": act_name,
            "section_desc": text[:10000]
        })

    return sections


def _parse_sections_with_llm(text: str, act_name: str, act_code: str, year: str) -> List[Dict]:
    """Use LLM to extract structured sections from legal text."""
    try:
        # Send chunks to avoid token limits
        chunk = text[:6000]
        response = ollama.chat(
            model=OLLAMA_MODEL,
            messages=[{
                "role": "user",
                "content": f"""Extract legal sections from this document text. The act is "{act_name}" ({act_code}), year {year}.

For each section found, output a JSON array where each element has:
- "chapter": chapter number (string)
- "section": section number (string)
- "section_title": title of the section
- "section_desc": full text/description of the section

Reply with ONLY a valid JSON array, no other text.

Document text:
{chunk}"""
            }]
        )
        content = response["message"]["content"]
        # Extract JSON array from response
        json_match = re.search(r'\[[\s\S]*\]', content)
        if json_match:
            raw_sections = json.loads(json_match.group())
            sections = []
            for s in raw_sections:
                sections.append({
                    "act_name": act_name,
                    "act_code": act_code,
                    "year": year,
                    "chapter": str(s.get("chapter", "")),
                    "chapter_title": s.get("chapter_title", ""),
                    "section": str(s.get("section", "")),
                    "section_title": s.get("section_title", ""),
                    "section_desc": s.get("section_desc", "")
                })
            return sections
    except Exception as e:
        print(f"⚠️ LLM section parsing failed: {e}")
    return []


# ─────────────────────────────────────────
#  4. STORE TO new_data.json
# ─────────────────────────────────────────

def load_new_data() -> List[Dict]:
    """Load existing new_data.json entries."""
    if NEW_DATA_FILE.exists():
        try:
            with open(NEW_DATA_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, Exception):
            return []
    return []


def save_new_data(entries: List[Dict]):
    """Save entries to new_data.json."""
    with open(NEW_DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(entries, f, indent=2, ensure_ascii=False)


def append_sections_to_new_data(new_sections: List[Dict]) -> int:
    """Append newly extracted sections to new_data.json. Returns count added."""
    existing = load_new_data()
    existing.extend(new_sections)
    save_new_data(existing)
    return len(new_sections)


# ─────────────────────────────────────────
#  5. UPDATE LAW_ACTS REGISTRY (runtime)
# ─────────────────────────────────────────

def register_new_act(act_name: str, act_code: str, filename: str = "new_data.json"):
    """Register a new act in LAW_ACTS if it doesn't exist yet."""
    if act_code not in LAW_ACTS:
        short_name = act_code.upper()
        LAW_ACTS[act_code] = {
            "name": act_name,
            "short_name": short_name,
            "file": filename
        }
        # Also update ACT_KEYWORDS
        ACT_KEYWORDS[act_name] = act_code
        print(f"📘 Registered new act: {act_name} → {act_code}")


# ─────────────────────────────────────────
#  6. INDEX UPLOADED CONTENT (ChromaDB)
# ─────────────────────────────────────────

def index_uploaded_sections(sections: List[Dict], vector_store) -> int:
    """
    Generate embeddings for extracted sections and add them to the
    vector store's uploaded_collection for retrieval alongside permanent data.
    """
    if not sections:
        return 0

    texts = []
    metadatas = []
    ids = []

    for sec in sections:
        # Build searchable text document (same format as permanent data)
        doc_text = f"""{sec['act_name']}

Chapter {sec.get('chapter', '')}: {sec.get('chapter_title', '')}

Section {sec['section']}
Title: {sec['section_title']}

Description:
{sec['section_desc']}

---
Act: {sec['act_code'].upper()}
Section Number: {sec['section']}"""

        texts.append(doc_text.strip())
        metadatas.append({
            "act": sec["act_code"],
            "act_name": sec["act_name"],
            "short_name": sec["act_code"].upper(),
            "section": str(sec["section"]),
            "section_title": sec.get("section_title", ""),
            "chapter": str(sec.get("chapter", "")),
            "chapter_title": sec.get("chapter_title", ""),
            "source": "uploaded"
        })
        ids.append(str(uuid.uuid4()))

    # Add to uploaded collection
    embeddings = vector_store.embedding_model.encode(texts).tolist()

    uploaded_collection = vector_store.get_uploaded_collection()
    uploaded_collection.add(
        documents=texts,
        embeddings=embeddings,
        metadatas=metadatas,
        ids=ids
    )

    print(f"✅ Indexed {len(texts)} uploaded sections into vector store")
    return len(texts)


# ─────────────────────────────────────────
#  7. DOCUMENT ANALYSIS (no question scenario)
# ─────────────────────────────────────────

def analyze_document(sections: List[Dict], text: str) -> Dict:
    """
    When no question is asked, automatically analyze the uploaded document
    and generate summary, legal implications, and next steps.
    """
    act_name = sections[0]["act_name"] if sections else "Unknown"
    act_code = sections[0]["act_code"] if sections else "unk"
    num_sections = len(sections)

    # Build a summary of detected sections
    section_list = []
    for s in sections[:15]:  # Cap at 15 for prompt
        section_list.append(
            f"Section {s['section']}: {s['section_title']}"
        )
    section_summary = "\n".join(section_list) if section_list else "No individual sections detected."

    try:
        response = ollama.chat(
            model=OLLAMA_MODEL,
            messages=[
                {"role": "system", "content": "You are an Indian legal document analyst. Analyze the uploaded legal document and provide a structured report."},
                {"role": "user", "content": f"""A user uploaded a legal PDF document. Here is what was extracted:

**Act Detected:** {act_name}
**Total Sections Found:** {num_sections}

**Sections:**
{section_summary}

**Document Excerpt (first 2000 chars):**
{text[:2000]}

Provide a structured analysis with:

**Document Summary**
(What is this document about — 2-3 sentences)

**Relevant Legal Sections Detected**
(List key sections found and their significance)

**Legal Implications**
(What does this document mean legally — key takeaways)

**Suggested Next Steps**
(What the user should do with this information)

**Disclaimer**: This is legal information, not professional legal advice."""}
            ]
        )
        analysis = response["message"]["content"]
    except Exception as e:
        analysis = (
            f"**Document Summary**\nUploaded document related to {act_name}.\n\n"
            f"**Sections Detected:** {num_sections}\n{section_summary}\n\n"
            f"**Note:** Automated analysis unavailable — {e}"
        )

    return {
        "act_name": act_name,
        "act_code": act_code,
        "total_sections": num_sections,
        "sections_preview": section_list,
        "analysis": analysis
    }


# ─────────────────────────────────────────
#  8. MAIN PIPELINE ENTRY POINT
# ─────────────────────────────────────────

def process_uploaded_pdf(
    pdf_bytes: bytes,
    filename: str,
    vector_store,
    question: Optional[str] = None
) -> Dict:
    """
    Full pipeline: extract → detect act → parse sections → store → index → answer/analyze.

    Args:
        pdf_bytes: Raw PDF file content
        filename: Original filename
        vector_store: LegalVectorStore instance
        question: Optional user question (if None, auto-analyze)

    Returns:
        Dict with processing results
    """
    print(f"📄 Processing uploaded PDF: {filename}")

    # Step 1: Extract text
    text = extract_text_from_bytes(pdf_bytes, filename)
    if not text or len(text.strip()) < 50:
        return {
            "success": False,
            "error": "Could not extract readable text from the PDF. The file may be scanned/image-based."
        }
    print(f"  📝 Extracted {len(text)} characters of text")

    # Step 2: Detect act
    act_name, act_code, year = detect_act_from_text(text)
    print(f"  📘 Detected: {act_name} ({act_code}) [{year}]")

    # Step 3: Parse sections
    sections = parse_sections_from_text(text, act_name, act_code, year)
    print(f"  📑 Parsed {len(sections)} sections")

    # Step 4: Store in new_data.json
    count_added = append_sections_to_new_data(sections)
    print(f"  💾 Saved {count_added} sections to new_data.json")

    # Step 5: Register act if new
    register_new_act(act_name, act_code)

    # Step 6: Index into vector store
    count_indexed = index_uploaded_sections(sections, vector_store)
    print(f"  🔍 Indexed {count_indexed} sections for search")

    # Step 7: Generate response
    if question:
        # User asked a question → answer using combined context
        return {
            "success": True,
            "act_name": act_name,
            "act_code": act_code,
            "year": year,
            "sections_found": len(sections),
            "sections_indexed": count_indexed,
            "has_question": True,
            "question": question,
            "sections": sections[:20]  # Preview
        }
    else:
        # No question → auto-analyze
        analysis = analyze_document(sections, text)
        return {
            "success": True,
            "act_name": act_name,
            "act_code": act_code,
            "year": year,
            "sections_found": len(sections),
            "sections_indexed": count_indexed,
            "has_question": False,
            "analysis": analysis,
            "sections": sections[:20]
        }
