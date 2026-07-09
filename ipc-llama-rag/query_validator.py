"""
Query Validator - Domain Restriction Engine for Indian Legal Assistant
Validates queries before they reach the RAG system
"""
import re
from typing import Dict, Tuple

# Legal domain keywords and patterns
LEGAL_KEYWORDS = {
    # Indian Law Acts
    'acts': [
        'ipc', 'indian penal code', 'crpc', 'criminal procedure', 'cpc', 'civil procedure',
        'iea', 'evidence act', 'hma', 'hindu marriage', 'ida', 'divorce act',
        'nia', 'negotiable instruments', 'mva', 'motor vehicles', 'it act',
        'posh', 'pocso', 'ndps', 'arms act', 'dowry', 'domestic violence',
        'consumer protection', 'right to information', 'rti', 'gst', 'income tax',
        'companies act', 'contract act', 'partnership act', 'arbitration',
        'limitation act', 'transfer of property', 'registration act',
        'notaries act', 'stamp act', 'court fees', 'advocates act',
        'bharatiya nyaya sanhita', 'bns', 'bharatiya nagarik suraksha sanhita', 'bnss',
        'bharatiya sakshya adhiniyam', 'bsa'
    ],
    
    # Legal terms
    'terms': [
        'section', 'धारा', 'કલમ', 'law', 'कानून', 'કાયદો', 'legal', 'court', 'अदालत', 'કોર્ટ',
        'judge', 'न्यायाधीश', 'advocate', 'lawyer', 'वकील', 'bail', 'जमानत', 'જામીન',
        'fir', 'complaint', 'शिकायत', 'ફરિયાદ', 'accused', 'आरोपी', 'victim', 'पीड़ित',
        'plaintiff', 'वादी', 'defendant', 'प्रतिवादी', 'witness', 'गवाह', 'સાક્ષી',
        'evidence', 'सबूत', 'પુરાવા', 'testimony', 'punishment', 'सजा', 'સજા',
        'imprisonment', 'कारावास', 'fine', 'जुर्माना', 'દંડ', 'penalty', 'acquittal',
        'conviction', 'appeal', 'अपील', 'અપીલ', 'petition', 'याचिका', 'અરજી',
        'affidavit', 'शपथ पत्र', 'notary', 'notarization', 'legalization',
        'jurisdiction', 'अधिकार क्षेत्र', 'summon', 'warrant', 'arrest', 'गिरफ्तारी',
        'custody', 'remand', 'trial', 'hearing', 'verdict', 'judgment', 'फैसला', 'ચુકાદો',
        'decree', 'order', 'injunction', 'stay', 'divorce', 'तलाक', 'છૂટાછેડા',
        'marriage', 'विवाह', 'લગ્ન', 'custody', 'alimony', 'maintenance', 'भरण-पोषण',
        'property', 'संपत्ति', 'મિલકત', 'inheritance', 'विरासत', 'will', 'वसीयत',
        'theft', 'चोरी', 'ચોરી', 'murder', 'हत्या', 'હત્યા', 'assault', 'fraud', 'धोखाधड़ी',
        'cheque bounce', 'चेक बाउंस', 'defamation', 'मानहानि', 'rape', 'kidnapping',
        'criminal', 'civil', 'constitution', 'संविधान', 'fundamental rights', 'मौलिक अधिकार',
        'writ', 'habeas corpus', 'mandamus', 'certiorari', 'prohibition', 'quo warranto',
        'anticipatory bail', 'regular bail', 'interim bail', 'police', 'पुलिस', 'પોલીસ',
        'magistrate', 'sessions', 'high court', 'supreme court', 'tribunal',
        'arbitration', 'mediation', 'lok adalat', 'legal aid', 'compensation', 'मुआवजा',
        'damages', 'negligence', 'tort', 'crime', 'offence', 'अपराध', 'ગુનો'
    ],
    
    # Legal procedures
    'procedures': [
        'how to file', 'कैसे दायर करें', 'કેવી રીતે દાખલ કરવું',
        'process', 'procedure', 'प्रक्रिया', 'પ્રક્રિયા', 'steps', 'कदम',
        'documents required', 'आवश्यक दस्तावेज', 'જરૂરી દસ્તાવેજો',
        'what to do', 'क्या करें', 'શું કરવું', 'where to go', 'कहां जाएं',
        'how long', 'कितना समय', 'format', 'draft', 'template',
        'apply', 'आवेदन', 'અરજી', 'register', 'पंजीकरण', 'નોંધણી'
    ],
    
    # Question patterns about law
    'question_patterns': [
        'what is the punishment', 'सजा क्या है', 'સજા શું છે',
        'what are the grounds', 'आधार क्या हैं', 'આધાર શું છે',
        'is it legal', 'क्या यह कानूनी है', 'શું તે કાયદેસર છે',
        'can i', 'क्या मैं', 'શું હું', 'rights', 'अधिकार', 'અધિકાર',
        'penalty for', 'के लिए सजा', 'માટે દંડ',
        'legal action', 'कानूनी कार्रवाई', 'કાનૂની કાર્યવાહી',
        'sue', 'मुकदमा', 'દાવો', 'remedies', 'उपाय', 'ઉપાય'
    ]
}

# Non-legal keywords (reject patterns)
NON_LEGAL_PATTERNS = {
    'programming': [
        'python', 'java', 'javascript', 'code', 'coding', 'programming',
        'array', 'list', 'function', 'class', 'object', 'variable',
        'loop', 'for loop', 'while', 'if else', 'algorithm', 'data structure',
        'html', 'css', 'react', 'angular', 'node', 'database', 'sql',
        'api', 'rest', 'json', 'xml', 'compile', 'debug', 'syntax',
        'recursion', 'sorting', 'binary', 'tree', 'graph', 'stack', 'queue',
        'linked list', 'hash', 'pointer', 'memory', 'runtime', 'exception'
    ],
    
    'mathematics': [
        'calculate', 'solve', 'equation', 'formula', 'math', 'maths',
        'algebra', 'geometry', 'calculus', 'trigonometry', 'derivative',
        'integral', 'matrix', 'vector', 'probability', 'statistics',
        'factorial', 'permutation', 'combination', 'logarithm', 'exponent',
        'quadratic', 'polynomial', 'fraction', 'percentage', 'ratio',
        'find the value', 'what is the sum', 'multiply', 'divide', 'subtract'
    ],
    
    'general': [
        'essay', 'write an essay', 'story', 'poem', 'letter writing',
        'recipe', 'cooking', 'travel', 'tourism', 'sports', 'cricket',
        'movie', 'song', 'actor', 'actress', 'entertainment',
        'weather', 'climate', 'geography', 'history of world',
        'science experiment', 'physics', 'chemistry', 'biology',
        'ai', 'machine learning', 'deep learning', 'neural network',
        'blockchain', 'cryptocurrency', 'bitcoin', 'nft',
        'stock market tips', 'investment advice', 'forex'
    ],
    
    'personal': [
        'tell me about yourself', 'who are you', 'what can you do',
        'hello', 'hi', 'how are you', 'good morning', 'good night',
        'thank you', 'thanks', 'bye', 'goodbye'
    ]
}

# Categories for accepted queries
LEGAL_CATEGORIES = {
    'law_identification': ['section', 'धारा', 'કલમ', 'ipc', 'crpc', 'cpc', 'act', 'अधिनियम'],
    'procedure': ['how to', 'कैसे', 'કેવી રીતે', 'process', 'प्रक्रिया', 'procedure', 'steps', 'file', 'apply'],
    'documents': ['documents', 'दस्तावेज', 'દસ્તાવેજ', 'required', 'आवश्यक', 'જરૂરી', 'papers', 'form'],
    'next_action': ['what to do', 'क्या करें', 'શું કરવું', 'next step', 'after', 'then what'],
    'explanation': ['what is', 'क्या है', 'શું છે', 'meaning', 'define', 'explain', 'समझाइए'],
    'authority': ['where', 'कहां', 'ક્યાં', 'which court', 'कौन सी अदालत', 'jurisdiction', 'police station']
}


def normalize_text(text: str) -> str:
    """Normalize text for matching"""
    return text.lower().strip()


def contains_legal_keywords(query: str) -> Tuple[bool, str]:
    """Check if query contains legal keywords"""
    query_lower = normalize_text(query)
    
    # Check for legal acts
    for act in LEGAL_KEYWORDS['acts']:
        if act in query_lower:
            return True, 'law_identification'
    
    # Check for legal terms
    for term in LEGAL_KEYWORDS['terms']:
        if term in query_lower:
            return True, 'explanation'
    
    # Check for legal procedures
    for proc in LEGAL_KEYWORDS['procedures']:
        if proc in query_lower:
            return True, 'procedure'
    
    # Check question patterns
    for pattern in LEGAL_KEYWORDS['question_patterns']:
        if pattern in query_lower:
            return True, 'explanation'
    
    return False, ''


def contains_non_legal_keywords(query: str) -> Tuple[bool, str]:
    """Check if query contains non-legal keywords"""
    query_lower = normalize_text(query)
    
    for category, keywords in NON_LEGAL_PATTERNS.items():
        for keyword in keywords:
            if keyword in query_lower:
                return True, category
    
    return False, ''


def determine_category(query: str) -> str:
    """Determine the legal category of the query"""
    query_lower = normalize_text(query)
    
    for category, keywords in LEGAL_CATEGORIES.items():
        for keyword in keywords:
            if keyword in query_lower:
                return category
    
    return 'explanation'  # Default category


def validate_query(query: str) -> Dict:
    """
    Main validation function - determines if query should be accepted or rejected
    
    Args:
        query: User's input query
        
    Returns:
        Dictionary with validation result
    """
    if not query or len(query.strip()) < 3:
        return {
            "status": "REJECTED",
            "reason": "Query too short",
            "message_to_user": "Please enter a valid legal question."
        }
    
    query_normalized = normalize_text(query)
    
    # First, check for non-legal keywords (strict rejection)
    is_non_legal, non_legal_category = contains_non_legal_keywords(query_normalized)
    
    # Check for legal keywords
    is_legal, legal_category = contains_legal_keywords(query_normalized)
    
    # If explicitly non-legal and not mixed with legal terms
    if is_non_legal and not is_legal:
        rejection_messages = {
            'programming': "I can only help with Indian legal questions. Please ask about laws, legal procedures, or required documents.",
            'mathematics': "I'm designed to assist with Indian legal matters only. Please ask about legal provisions, court procedures, or your legal rights.",
            'general': "This system is specialized for Indian legal assistance. Please ask questions about Indian laws, legal procedures, or legal documents.",
            'personal': "Hello! I'm the Indian Legal Assistant. How can I help you with legal questions about Indian laws?"
        }
        
        # Special handling for greetings - accept them with a note
        if non_legal_category == 'personal':
            greeting_words = ['hello', 'hi', 'hey', 'good morning', 'good afternoon', 'good evening']
            if any(g in query_normalized for g in greeting_words):
                return {
                    "status": "ACCEPTED",
                    "category": "greeting",
                    "reason": "User greeting - system will respond with introduction",
                    "is_greeting": True
                }
        
        return {
            "status": "REJECTED",
            "reason": f"Query relates to {non_legal_category}, not Indian legal domain",
            "message_to_user": rejection_messages.get(non_legal_category, 
                "This system supports Indian legal questions only. Please ask about laws, legal procedures, or required documents.")
        }
    
    # If legal keywords found, accept
    if is_legal:
        category = determine_category(query_normalized)
        return {
            "status": "ACCEPTED",
            "category": category,
            "reason": "Query is related to Indian legal information"
        }
    
    # If no clear indicators, use heuristics
    # Check for question words with legal context
    legal_question_patterns = [
        r'\b(what|how|where|when|who|which|can|is|are)\b.*\b(law|legal|court|police|case|complaint|rights?)\b',
        r'\b(punishment|penalty|fine|jail|prison|sentence|bail)\b',
        r'\b(sue|file|register|lodge|complain|petition)\b',
        r'(क्या|कैसे|कहां|कब|कौन|किस).*?(कानून|कोर्ट|पुलिस|मामला|अधिकार)',
        r'(શું|કેવી રીતે|ક્યાં|ક્યારે|કોણ).*?(કાયદો|કોર્ટ|પોલીસ|કેસ|અધિકાર)'
    ]
    
    for pattern in legal_question_patterns:
        if re.search(pattern, query_normalized, re.IGNORECASE):
            return {
                "status": "ACCEPTED",
                "category": determine_category(query_normalized),
                "reason": "Query appears to be legal in nature"
            }
    
    # Default: If query is ambiguous but not clearly non-legal, accept with caution
    # This allows the RAG system to handle edge cases
    if len(query_normalized.split()) >= 3:
        return {
            "status": "ACCEPTED",
            "category": "explanation",
            "reason": "Query accepted for legal context evaluation",
            "needs_verification": True
        }
    
    return {
        "status": "REJECTED",
        "reason": "Unable to determine if query is legal in nature",
        "message_to_user": "Please ask a specific question about Indian laws, legal procedures, or required documents."
    }


# Convenience function for API integration
def is_query_valid(query: str) -> Tuple[bool, Dict]:
    """
    Simple validation check for API use
    
    Returns:
        Tuple of (is_valid, validation_result)
    """
    result = validate_query(query)
    return result.get("status") == "ACCEPTED", result


if __name__ == "__main__":
    # Test cases
    test_queries = [
        "What is the punishment for murder in India?",
        "How to file an FIR?",
        "Write a Python program to sort an array",
        "What are the grounds for divorce?",
        "Calculate the factorial of 5",
        "तलाक के लिए क्या दस्तावेज चाहिए?",
        "ચોરીની સજા શું છે?",
        "What is machine learning?",
        "Section 420 IPC explained",
        "Hello, how are you?"
    ]
    
    print("Query Validator Test Results")
    print("=" * 60)
    
    for query in test_queries:
        result = validate_query(query)
        status = "✅" if result["status"] == "ACCEPTED" else "❌"
        print(f"\n{status} Query: {query[:50]}...")
        print(f"   Result: {result}")
