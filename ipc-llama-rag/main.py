"""
Main entry point for the Indian Legal Assistant
Run this script to start the application
"""
import subprocess
import sys
import os
import time

def check_ollama():
    """Check if Ollama is running"""
    import socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    result = sock.connect_ex(('localhost', 11434))
    sock.close()
    return result == 0

def main():
    print("""
    ╔═══════════════════════════════════════════════════════════╗
    ║                                                           ║
    ║   ⚖️  INDIAN LEGAL ASSISTANT                              ║
    ║   LLM-based Intelligent Legal Assistance System           ║
    ║                                                           ║
    ╚═══════════════════════════════════════════════════════════╝
    """)
    
    # Check if Ollama is running
    print("🔍 Checking Ollama connection...")
    if not check_ollama():
        print("⚠️  Ollama is not running!")
        print("   Please start Ollama first: 'ollama serve'")
        print("   Then run this script again.")
        sys.exit(1)
    print("✅ Ollama is running")
    
    # Import and initialize
    print("\n📦 Loading modules...")
    from vector_store import get_vector_store
    from rag_engine import get_rag_engine
    
    # Check if index needs to be built
    print("\n🔍 Checking vector index...")
    vs = get_vector_store()
    
    if vs.collection.count() == 0:
        print("📚 Building vector index (this may take a few minutes)...")
        count = vs.build_index()
        print(f"✅ Index built with {count} documents")
    else:
        print(f"✅ Index ready with {vs.collection.count()} documents")
    
    # Start the server
    print("\n🚀 Starting FastAPI server...")
    print("=" * 60)
    print("   📍 Open your browser: http://localhost:8000")
    print("   📚 API Documentation: http://localhost:8000/api/docs")
    print("   🛑 Press Ctrl+C to stop")
    print("=" * 60)
    
    import uvicorn
    uvicorn.run(
        "api:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info"
    )

if __name__ == "__main__":
    main()
