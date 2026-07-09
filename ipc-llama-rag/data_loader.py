"""
Data Loader Module for Indian Legal Documents
Handles loading and processing of all Indian law acts from JSON files
"""
import json
import os
import requests
from typing import Dict, List, Optional
from pathlib import Path
from config import BASE_DIR, DATA_DIR, LAW_ACTS

# GitHub raw URLs for law datasets
GITHUB_BASE_URL = "https://raw.githubusercontent.com/civictech-India/Indian-Law-Penal-Code-Json/main"


def download_law_file(act_key: str) -> bool:
    """Download a law act JSON file from GitHub if not present locally"""
    act_info = LAW_ACTS.get(act_key)
    if not act_info:
        print(f"❌ Unknown act: {act_key}")
        return False
    
    filename = act_info["file"]
    local_path = DATA_DIR / filename
    
    # Check if file already exists locally or in base directory
    if local_path.exists():
        print(f"✅ {act_info['short_name']} already exists at {local_path}")
        return True
    
    base_path = BASE_DIR / filename
    if base_path.exists():
        # Copy from base to data directory
        import shutil
        shutil.copy(base_path, local_path)
        print(f"✅ Copied {act_info['short_name']} to data directory")
        return True
    
    # Download from GitHub
    url = f"{GITHUB_BASE_URL}/{filename}"
    print(f"📥 Downloading {act_info['short_name']} from GitHub...")
    
    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        
        with open(local_path, 'w', encoding='utf-8') as f:
            f.write(response.text)
        
        print(f"✅ Downloaded {act_info['short_name']} successfully")
        return True
    except Exception as e:
        print(f"❌ Failed to download {act_info['short_name']}: {e}")
        return False


def download_all_laws() -> Dict[str, bool]:
    """Download all law act files from GitHub"""
    results = {}
    for act_key in LAW_ACTS.keys():
        results[act_key] = download_law_file(act_key)
    return results


def load_law_data(act_key: str) -> Optional[List[Dict]]:
    """Load a specific law act from JSON file"""
    act_info = LAW_ACTS.get(act_key)
    if not act_info:
        return None
    
    filename = act_info["file"]
    
    # Try data directory first, then base directory
    for path in [DATA_DIR / filename, BASE_DIR / filename]:
        if path.exists():
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                print(f"❌ Error loading {filename}: {e}")
                return None
    
    print(f"❌ File not found: {filename}")
    return None


def format_law_document(item: Dict, act_key: str) -> str:
    """Format a law section into a readable document for embedding"""
    act_info = LAW_ACTS.get(act_key, {})
    act_name = act_info.get("name", "Unknown Act")
    short_name = act_info.get("short_name", "")
    
    # Handle different JSON structures
    chapter = item.get("chapter", item.get("Chapter", ""))
    chapter_title = item.get("chapter_title", item.get("ChapterTitle", item.get("chapter_name", "")))
    section = item.get("Section", item.get("section", item.get("SectionNo", "")))
    section_title = item.get("section_title", item.get("SectionTitle", item.get("title", "")))
    section_desc = item.get("section_desc", item.get("SectionDesc", item.get("description", item.get("content", ""))))
    
    document = f"""
{act_name} ({short_name})

Chapter {chapter}: {chapter_title}

Section {section}
Title: {section_title}

Description:
{section_desc}

---
Act: {short_name}
Section Number: {section}
"""
    return document.strip()


def load_all_law_documents() -> List[Dict]:
    """Load all law documents from all available acts"""
    all_documents = []
    
    for act_key, act_info in LAW_ACTS.items():
        data = load_law_data(act_key)
        if data:
            for item in data:
                doc_text = format_law_document(item, act_key)
                section = item.get("Section", item.get("section", item.get("SectionNo", "")))
                
                all_documents.append({
                    "text": doc_text,
                    "metadata": {
                        "act": act_key,
                        "act_name": act_info["name"],
                        "short_name": act_info["short_name"],
                        "section": str(section),
                        "chapter": str(item.get("chapter", item.get("Chapter", ""))),
                        "chapter_title": item.get("chapter_title", item.get("ChapterTitle", "")),
                        "section_title": item.get("section_title", item.get("SectionTitle", ""))
                    }
                })
            print(f"✅ Loaded {len(data)} sections from {act_info['short_name']}")
    
    print(f"\n📚 Total documents loaded: {len(all_documents)}")
    return all_documents


if __name__ == "__main__":
    # Test the data loader
    print("Downloading all law datasets...")
    download_all_laws()
    
    print("\nLoading all documents...")
    docs = load_all_law_documents()
    
    if docs:
        print(f"\nSample document:\n{docs[0]['text'][:500]}...")
