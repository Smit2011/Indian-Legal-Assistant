"""
RAG Engine Module for Indian Legal Assistant
Combines vector search with LLM to generate intelligent legal responses
"""
import ollama
from typing import List, Dict, Optional, Generator
import json

from config import (
    OLLAMA_MODEL,
    OLLAMA_BASE_URL,
    SYSTEM_PROMPT,
    TOP_K_RESULTS,
    MAX_CONTEXT_LENGTH,
    LAW_ACTS
)
from vector_store import get_vector_store


# Language-specific prompts
LANGUAGE_PROMPTS = {
    "english": "Please respond in English.",
    "hindi": "कृपया हिंदी में उत्तर दें। Please respond entirely in Hindi language using Devanagari script.",
    "gujarati": "કૃપા કરીને ગુજરાતીમાં જવાબ આપો। Please respond entirely in Gujarati language using Gujarati script."
}

SUMMARIZE_PROMPT = """
Please provide a BRIEF SUMMARY (maximum 3-4 sentences) of the relevant legal provisions. 
Focus only on the key points and main punishment/provision.
Do not include detailed explanations or examples.
"""


class LegalRAGEngine:
    """RAG Engine for answering legal questions using retrieved context"""
    
    def __init__(self):
        """Initialize the RAG engine"""
        print("🔄 Initializing Legal RAG Engine...")
        self.vector_store = get_vector_store()
        self.model = OLLAMA_MODEL
        
        # Test Ollama connection
        self._test_ollama_connection()
        
        print(f"✅ RAG Engine initialized with model: {self.model}")
    
    def _test_ollama_connection(self) -> bool:
        """Test if Ollama is available"""
        try:
            ollama.list()
            print("✅ Ollama connection successful")
            return True
        except Exception as e:
            print(f"⚠️ Ollama connection failed: {e}")
            print("   Make sure Ollama is running: ollama serve")
            return False
    
    def _format_context(self, search_results: List[Dict]) -> str:
        """Format search results into context for the LLM"""
        if not search_results:
            return "No relevant legal provisions found."
        
        context_parts = []
        for i, result in enumerate(search_results, 1):
            meta = result.get("metadata", {})
            source_tag = ""
            if result.get("source_type") == "uploaded":
                source_tag = " [FROM UPLOADED DOCUMENT]"
            context_parts.append(f"""
--- RELEVANT PROVISION {i}{source_tag} ---
Act: {meta.get('act_name', 'Unknown')} ({meta.get('short_name', '')})
Section: {meta.get('section', 'N/A')}
Title: {meta.get('section_title', 'N/A')}
Chapter: {meta.get('chapter', 'N/A')} - {meta.get('chapter_title', '')}

Content:
{result.get('document', '')}
""")
        
        return "\n".join(context_parts)
    
    def _build_prompt(self, query: str, context: str, language: str = "english", summarize: bool = False) -> str:
        """Build the prompt for the LLM with language and summarize options"""
        
        language_instruction = LANGUAGE_PROMPTS.get(language.lower(), LANGUAGE_PROMPTS["english"])
        summarize_instruction = SUMMARIZE_PROMPT if summarize else ""
        
        return f"""Based on the following relevant Indian legal provisions, answer the user's question.

RELEVANT LEGAL PROVISIONS:
{context}

USER'S QUESTION:
{query}

INSTRUCTIONS:
{language_instruction}
{summarize_instruction}

Format your response as follows:

**Quick Answer** (2-3 lines directly answering the question)

**Detailed Explanation** (short paragraphs or bullet points)

**Applicable Law** (list relevant sections with Act name and brief relevance)

**What You Can Do** (practical next steps if applicable)

**Disclaimer**: This is legal information, not professional legal advice. Consult a qualified lawyer for your specific situation.

Use ONLY the legal provisions above. Do NOT invent any sections or facts. If the context doesn't fully answer the question, say so clearly."""
    
    def query(
        self, 
        question: str, 
        act_filter: Optional[str] = None,
        n_results: int = TOP_K_RESULTS,
        language: str = "english",
        summarize: bool = False
    ) -> Dict:
        """
        Process a legal question and generate a response
        
        Args:
            question: The user's legal question
            act_filter: Optional filter to search within a specific act (e.g., 'ipc', 'crpc')
            n_results: Number of relevant documents to retrieve
            language: Output language (english, hindi, gujarati)
            summarize: Whether to provide a brief summary instead of detailed answer
            
        Returns:
            Dictionary containing the answer and source documents
        """
        # Step 1: Retrieve relevant documents
        search_results = self.vector_store.search(
            query=question,
            n_results=n_results,
            act_filter=act_filter
        )
        
        # Step 2: Format context
        context = self._format_context(search_results)
        
        # Step 3: Build prompt with language and summarize options
        prompt = self._build_prompt(question, context, language, summarize)
        
        # Step 4: Generate response using Ollama
        try:
            response = ollama.chat(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt}
                ]
            )
            
            answer = response["message"]["content"]
        except Exception as e:
            answer = f"I apologize, but I'm unable to generate a response at the moment. Error: {str(e)}\n\nHowever, here are the relevant legal provisions I found:\n\n{context}"
        
        # Step 5: Prepare sources
        sources = []
        for result in search_results:
            meta = result.get("metadata", {})
            sources.append({
                "act": meta.get("short_name", ""),
                "act_full_name": meta.get("act_name", ""),
                "section": meta.get("section", ""),
                "section_title": meta.get("section_title", ""),
                "chapter": meta.get("chapter", ""),
                "chapter_title": meta.get("chapter_title", ""),
                "relevance_score": round(result.get("relevance_score", 0), 3),
                "content": result.get("document", "")
            })
        
        return {
            "question": question,
            "answer": answer,
            "sources": sources,
            "act_filter": act_filter,
            "model": self.model,
            "language": language,
            "summarized": summarize
        }
    
    def query_stream(
        self, 
        question: str, 
        act_filter: Optional[str] = None,
        n_results: int = TOP_K_RESULTS,
        language: str = "english",
        summarize: bool = False
    ) -> Generator[str, None, None]:
        """
        Stream the response for a legal question
        
        Yields:
            String chunks of the response
        """
        # Step 1: Retrieve relevant documents
        search_results = self.vector_store.search(
            query=question,
            n_results=n_results,
            act_filter=act_filter
        )
        
        # Step 2: Format context
        context = self._format_context(search_results)
        
        # Step 3: Build prompt
        prompt = self._build_prompt(question, context, language, summarize)
        
        # Step 4: Stream response using Ollama
        try:
            stream = ollama.chat(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt}
                ],
                stream=True
            )
            
            for chunk in stream:
                if "message" in chunk and "content" in chunk["message"]:
                    yield chunk["message"]["content"]
                    
        except Exception as e:
            yield f"Error generating response: {str(e)}"
    
    def get_available_acts(self) -> List[Dict]:
        """Get list of available law acts"""
        return [
            {"key": key, **info}
            for key, info in LAW_ACTS.items()
        ]


# Singleton instance
_rag_engine_instance: Optional[LegalRAGEngine] = None


def get_rag_engine() -> LegalRAGEngine:
    """Get or create the RAG engine singleton"""
    global _rag_engine_instance
    if _rag_engine_instance is None:
        _rag_engine_instance = LegalRAGEngine()
    return _rag_engine_instance


if __name__ == "__main__":
    # Test the RAG engine
    engine = get_rag_engine()
    
    # Ensure index is built
    if engine.vector_store.collection.count() == 0:
        print("\n📚 Building vector index...")
        engine.vector_store.build_index()
    
    # Test queries in different languages
    question = "What is the punishment for murder in India?"
    
    print(f"\n{'='*60}")
    print(f"Testing in English...")
    result = engine.query(question, language="english")
    print(result["answer"][:300])
    
    print(f"\n{'='*60}")
    print(f"Testing in Hindi...")
    result = engine.query(question, language="hindi")
    print(result["answer"][:300])
