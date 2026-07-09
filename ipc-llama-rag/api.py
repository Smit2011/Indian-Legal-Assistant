"""
FastAPI Server for Indian Legal Assistant
Provides REST API endpoints for the legal RAG system
"""
from fastapi import FastAPI, HTTPException, Query, UploadFile, File, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, StreamingResponse, Response
from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List
import json
import os

from config import BASE_DIR, LAW_ACTS
from vector_store import get_vector_store
from rag_engine import get_rag_engine
from pdf_generator import generate_legal_pdf
from query_validator import validate_query, is_query_valid
from database import (
    init_database, create_user, authenticate_user, 
    validate_session, logout_user, get_user_by_id,
    save_query_history, get_query_history, reset_user_password,
    create_otp_record, verify_otp_record, reset_password_with_otp
)
from email_service import send_otp_email
from pdf_processor import process_uploaded_pdf, load_new_data, analyze_document

# Initialize FastAPI app
app = FastAPI(
    title="Indian Legal Assistant API",
    description="LLM-based Intelligent Legal Assistance System for Indian Laws",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
static_dir = BASE_DIR / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


# Pydantic models
class QueryRequest(BaseModel):
    question: str = Field(..., min_length=3, description="The legal question to ask")
    act_filter: Optional[str] = Field(None, description="Filter by specific act (e.g., 'ipc', 'crpc')")
    n_results: int = Field(5, ge=1, le=10, description="Number of relevant documents to retrieve")
    language: str = Field("english", description="Output language: english, hindi, gujarati")
    summarize: bool = Field(False, description="Whether to provide a brief summary")


class Source(BaseModel):
    act: str
    act_full_name: str
    section: str
    section_title: str
    chapter: str
    chapter_title: str
    relevance_score: float
    content: Optional[str] = None


class QueryResponse(BaseModel):
    question: str
    answer: str
    sources: List[Source]
    act_filter: Optional[str]
    model: str
    language: str
    summarized: bool


class PDFRequest(BaseModel):
    question: str
    answer: str
    sources: List[dict]
    language: str = "english"
    summarized: bool = False


class StatsResponse(BaseModel):
    total_documents: int
    collection_name: str
    embedding_model: str
    available_acts: List[dict]
    status: str


class ActInfo(BaseModel):
    key: str
    name: str
    short_name: str
    file: str


# Global instances (lazy loaded)
_vector_store = None
_rag_engine = None


def get_initialized_vector_store():
    global _vector_store
    if _vector_store is None:
        _vector_store = get_vector_store()
    return _vector_store


def get_initialized_rag_engine():
    global _rag_engine
    if _rag_engine is None:
        _rag_engine = get_rag_engine()
    return _rag_engine


# API Endpoints
@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the main web interface"""
    html_path = BASE_DIR / "static" / "index.html"
    if html_path.exists():
        with open(html_path, 'r', encoding='utf-8') as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(content="""
    <html>
        <head><title>Indian Legal Assistant</title></head>
        <body>
            <h1>🏛️ Indian Legal Assistant</h1>
            <p>API is running. Visit <a href="/api/docs">/api/docs</a> for documentation.</p>
        </body>
    </html>
    """)


@app.get("/login", response_class=HTMLResponse)
async def login_page():
    """Serve the login/signup page"""
    html_path = BASE_DIR / "static" / "login.html"
    if html_path.exists():
        with open(html_path, 'r', encoding='utf-8') as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(content="<h1>Login page not found</h1>")


@app.get("/forgot-password", response_class=HTMLResponse)
async def forgot_password_page():
    """Serve the forgot-password page"""
    html_path = BASE_DIR / "static" / "forgot-password.html"
    if html_path.exists():
        with open(html_path, 'r', encoding='utf-8') as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(content="<h1>Page not found</h1>")


@app.get("/verify-otp", response_class=HTMLResponse)
async def verify_otp_page():
    """Serve the OTP verification page"""
    html_path = BASE_DIR / "static" / "verify-otp.html"
    if html_path.exists():
        with open(html_path, 'r', encoding='utf-8') as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(content="<h1>Page not found</h1>")


@app.get("/reset-password", response_class=HTMLResponse)
async def reset_password_page():
    """Serve the new-password page"""
    html_path = BASE_DIR / "static" / "reset-password.html"
    if html_path.exists():
        with open(html_path, 'r', encoding='utf-8') as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(content="<h1>Page not found</h1>")


@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "Indian Legal Assistant API"}


@app.get("/api/stats", response_model=StatsResponse)
async def get_stats():
    """Get system statistics"""
    try:
        vs = get_initialized_vector_store()
        stats = vs.get_stats()
        
        available_acts = [
            {"key": key, **info}
            for key, info in LAW_ACTS.items()
        ]
        
        return StatsResponse(
            total_documents=stats["total_documents"],
            collection_name=stats["collection_name"],
            embedding_model=stats["embedding_model"],
            available_acts=available_acts,
            status="ready" if stats["total_documents"] > 0 else "needs_indexing"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/acts", response_model=List[ActInfo])
async def get_available_acts():
    """Get list of available law acts"""
    return [
        ActInfo(key=key, **info)
        for key, info in LAW_ACTS.items()
    ]


@app.post("/api/validate")
async def validate_user_query(question: str = Query(..., min_length=1)):
    """
    Validate if a query is legal in nature before processing
    
    This endpoint performs domain restriction checking and returns
    JSON with validation status and appropriate messaging.
    
    Returns:
        JSON with status (ACCEPTED/REJECTED), category, and messages
    """
    result = validate_query(question)
    return result


@app.post("/api/query", response_model=QueryResponse)
async def query_legal_assistant(
    request: QueryRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Ask a legal question and get an AI-powered response
    
    The system will:
    1. Validate that the query is legal in nature
    2. Search for relevant legal provisions across Indian law acts
    3. Generate a comprehensive answer using an LLM
    4. Provide source citations for transparency
    
    Supports multiple languages (English, Hindi, Gujarati) and summarization.
    Saves query history for authenticated users.
    """
    try:
        # Get current user if authenticated
        current_user = None
        if authorization:
            token = authorization[7:] if authorization.startswith("Bearer ") else authorization
            current_user = validate_session(token)
        
        # === QUERY VALIDATION ===
        # Validate query before processing
        validation_result = validate_query(request.question)
        
        if validation_result.get("status") == "REJECTED":
            # Return a friendly response instead of an error
            return QueryResponse(
                question=request.question,
                answer=validation_result.get("message_to_user", 
                    "This system is designed to assist with Indian legal questions only. "
                    "Please ask about laws, legal procedures, court processes, or required documents."),
                sources=[],
                act_filter=request.act_filter,
                model="validation",
                language=request.language,
                summarized=False
            )
        
        # Handle greetings specially
        if validation_result.get("is_greeting"):
            return QueryResponse(
                question=request.question,
                answer="🏛️ **Welcome to Indian Legal Assistant!**\n\n"
                       "I'm your AI-powered legal information assistant. I can help you with:\n\n"
                       "• **Understanding Indian Laws** - IPC, CrPC, CPC, Evidence Act, and more\n"
                       "• **Legal Procedures** - How to file FIR, complaints, petitions\n"
                       "• **Required Documents** - What papers you need for legal processes\n"
                       "• **Legal Rights** - Your rights in various situations\n"
                       "• **Punishments & Penalties** - Legal consequences for offences\n\n"
                       "**Try asking:**\n"
                       "- What is the punishment for theft?\n"
                       "- How to file an FIR?\n"
                       "- What are grounds for divorce?\n"
                       "- तलाक के लिए क्या दस्तावेज चाहिए?\n"
                       "- ચોરીની સજા શું છે?\n\n"
                       "*Note: I provide legal information, not legal advice. "
                       "For specific legal matters, please consult a qualified lawyer.*",
                sources=[],
                act_filter=None,
                model="system",
                language=request.language,
                summarized=False
            )
        
        # === PROCEED WITH RAG ===
        engine = get_initialized_rag_engine()
        
        # Check if index is built
        if engine.vector_store.collection.count() == 0:
            raise HTTPException(
                status_code=503, 
                detail="Vector index not built. Please run /api/build-index first."
            )
        
        result = engine.query(
            question=request.question,
            act_filter=request.act_filter,
            n_results=request.n_results,
            language=request.language,
            summarize=request.summarize
        )
        
        # Save to query history if user is authenticated
        if current_user:
            try:
                save_query_history(
                    user_id=current_user["user_id"],
                    question=request.question,
                    answer=result.get("answer", ""),
                    language=request.language,
                    act_filter=request.act_filter
                )
            except Exception as e:
                print(f"Failed to save query history: {e}")
        
        return QueryResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/query/stream")
async def query_legal_assistant_stream(
    question: str = Query(..., min_length=3),
    act_filter: Optional[str] = Query(None),
    n_results: int = Query(5, ge=1, le=10),
    language: str = Query("english"),
    summarize: bool = Query(False)
):
    """
    Stream a legal question response (for real-time UI updates)
    """
    try:
        engine = get_initialized_rag_engine()
        
        if engine.vector_store.collection.count() == 0:
            raise HTTPException(
                status_code=503, 
                detail="Vector index not built."
            )
        
        def generate():
            for chunk in engine.query_stream(question, act_filter, n_results, language, summarize):
                yield f"data: {json.dumps({'content': chunk})}\n\n"
            yield "data: [DONE]\n\n"
        
        return StreamingResponse(
            generate(),
            media_type="text/event-stream"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/generate-pdf")
async def generate_pdf(request: PDFRequest):
    """
    Generate a professional PDF document from the legal query response
    
    Returns a downloadable PDF file with proper legal document formatting.
    """
    try:
        pdf_buffer = generate_legal_pdf(
            question=request.question,
            answer=request.answer,
            sources=request.sources,
            language=request.language,
            summarized=request.summarized
        )
        
        return Response(
            content=pdf_buffer.getvalue(),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename=legal_opinion_{request.language}.pdf"
            }
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {str(e)}")


@app.post("/api/build-index")
async def build_index(force_rebuild: bool = False):
    """
    Build or rebuild the vector index from law documents
    
    This should be run once after starting the server, or when law data is updated.
    """
    try:
        vs = get_initialized_vector_store()
        count = vs.build_index(force_rebuild=force_rebuild)
        
        return {
            "status": "success",
            "message": f"Index built successfully with {count} documents",
            "total_documents": count
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/search")
async def search_documents(
    query: str = Query(..., min_length=2),
    act_filter: Optional[str] = Query(None),
    n_results: int = Query(5, ge=1, le=20)
):
    """
    Search for relevant legal documents without LLM generation
    
    Useful for quick lookups and browsing legal provisions.
    """
    try:
        vs = get_initialized_vector_store()
        
        if vs.collection.count() == 0:
            raise HTTPException(
                status_code=503, 
                detail="Vector index not built."
            )
        
        results = vs.search(query, n_results, act_filter)
        
        return {
            "query": query,
            "results": [
                {
                    "content": r["document"],
                    "metadata": r["metadata"],
                    "relevance_score": round(r["relevance_score"], 3)
                }
                for r in results
            ],
            "total": len(results)
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# Example queries endpoint
@app.get("/api/examples")
async def get_example_queries():
    """Get example queries to help users get started"""
    return {
        "examples": [
            {
                "question": "What is the punishment for murder in India?",
                "category": "Criminal Law",
                "act": "ipc"
            },
            {
                "question": "What are the grounds for divorce under Hindu law?",
                "category": "Family Law",
                "act": "hma"
            },
            {
                "question": "Define theft according to Indian Penal Code",
                "category": "Criminal Law",
                "act": "ipc"
            },
            {
                "question": "What is the procedure for filing a civil suit?",
                "category": "Civil Procedure",
                "act": "cpc"
            },
            {
                "question": "What are the penalties for drunk driving?",
                "category": "Traffic Law",
                "act": "mva"
            },
            {
                "question": "How to file a cheque bounce case?",
                "category": "Commercial Law",
                "act": "nia"
            },
            {
                "question": "What constitutes valid evidence in court?",
                "category": "Evidence Law",
                "act": "iea"
            },
            {
                "question": "What is anticipatory bail and when can it be granted?",
                "category": "Criminal Procedure",
                "act": "crpc"
            }
        ],
        "languages": [
            {"code": "english", "name": "English", "native": "English"},
            {"code": "hindi", "name": "Hindi", "native": "हिंदी"},
            {"code": "gujarati", "name": "Gujarati", "native": "ગુજરાતી"}
        ]
    }


# Speech transcription endpoint
_transcriber = None

def get_initialized_transcriber():
    """Initialize transcriber lazily"""
    global _transcriber
    if _transcriber is None:
        try:
            from speech_transcriber import get_transcriber
            _transcriber = get_transcriber()
        except Exception as e:
            print(f"⚠️ Speech transcriber not available: {e}")
            _transcriber = None
    return _transcriber


@app.post("/api/transcribe")
async def transcribe_audio(
    audio: UploadFile = File(...),
    language: Optional[str] = None
):
    """
    Transcribe speech audio to text using OpenAI Whisper
    
    Supports English, Hindi, and Gujarati with auto-detection.
    
    Args:
        audio: Audio file (webm, mp3, wav, m4a, etc.)
        language: Optional language hint (english, hindi, gujarati)
        
    Returns:
        Transcribed text and detected language
    """
    transcriber = get_initialized_transcriber()
    
    if transcriber is None:
        raise HTTPException(
            status_code=503,
            detail="Speech transcription service not available. Check OPENAI_API_KEY."
        )
    
    try:
        # Read audio content
        audio_content = await audio.read()
        
        # Transcribe
        result = transcriber.transcribe_bytes(
            audio_bytes=audio_content,
            filename=audio.filename or "audio.webm",
            language=language
        )
        
        if result["success"]:
            return {
                "success": True,
                "text": result["text"],
                "language": result["language"],
                "duration": result.get("duration")
            }
        else:
            raise HTTPException(
                status_code=500,
                detail=f"Transcription failed: {result.get('error', 'Unknown error')}"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Transcription error: {str(e)}")


# ============ Authentication Models ============

class RegisterRequest(BaseModel):
    email: str = Field(..., description="User email address")
    password: str = Field(..., min_length=6, description="Password (min 6 characters)")
    full_name: str = Field(..., min_length=2, description="Full name")
    phone: Optional[str] = Field(None, description="Phone number (optional)")


class LoginRequest(BaseModel):
    email: str = Field(..., description="User email address")
    password: str = Field(..., description="Password")


class ResetPasswordRequest(BaseModel):
    email: str = Field(..., description="User email address")
    new_password: str = Field(..., min_length=8, description="New password (min 8 characters)")


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., description="Registered email address")


class VerifyOtpRequest(BaseModel):
    email: str = Field(..., description="Email used for forgot password")
    otp: str = Field(..., min_length=6, max_length=6, description="6-digit OTP")


class ResetPasswordOtpRequest(BaseModel):
    email: str = Field(..., description="Email used for forgot password")
    new_password: str = Field(..., min_length=8, description="New password")


class AuthResponse(BaseModel):
    success: bool
    message: str
    token: Optional[str] = None
    user: Optional[dict] = None


class UserProfile(BaseModel):
    id: int
    email: str
    full_name: str
    phone: Optional[str]
    created_at: str
    last_login: Optional[str]


# ============ Authentication Helper ============

async def get_current_user(authorization: Optional[str] = Header(None)):
    """Validate token and get current user"""
    if not authorization:
        return None
    
    # Extract token from "Bearer <token>" format
    if authorization.startswith("Bearer "):
        token = authorization[7:]
    else:
        token = authorization
    
    user = validate_session(token)
    return user


# ============ Authentication Endpoints ============

@app.post("/api/auth/register", response_model=AuthResponse, tags=["Authentication"])
async def register(request: RegisterRequest):
    """Register a new user account"""
    result = create_user(
        email=request.email,
        password=request.password,
        full_name=request.full_name,
        phone=request.phone
    )
    
    if result["success"]:
        # Auto-login after registration
        auth = authenticate_user(request.email, request.password)
        if auth["success"]:
            return AuthResponse(
                success=True,
                message="Registration successful",
                token=auth["token"],
                user=auth["user"]
            )
        return AuthResponse(
            success=True,
            message="Registration successful. Please login.",
            token=None,
            user=None
        )
    else:
        raise HTTPException(status_code=400, detail=result.get("error", "Registration failed"))


@app.post("/api/auth/login", response_model=AuthResponse, tags=["Authentication"])
async def login(request: LoginRequest):
    """Login with email and password"""
    result = authenticate_user(request.email, request.password)
    
    if result["success"]:
        return AuthResponse(
            success=True,
            message="Login successful",
            token=result["token"],
            user=result["user"]
        )
    else:
        raise HTTPException(status_code=401, detail=result.get("error", "Invalid credentials"))


@app.post("/api/auth/reset-password", tags=["Authentication"])
async def reset_password(request: ResetPasswordRequest):
    """Reset a user's password (legacy, direct reset)"""
    import re
    pw = request.new_password
    if len(pw) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")
    if not re.search(r'[A-Z]', pw):
        raise HTTPException(status_code=400, detail="Password must contain at least one uppercase letter")
    if not re.search(r'[0-9]', pw):
        raise HTTPException(status_code=400, detail="Password must contain at least one number")
    if not re.search(r'[!@#$%^&*()_+\-=\[\]{};:\'"\\|,.<>\/?]', pw):
        raise HTTPException(status_code=400, detail="Password must contain at least one special character")

    result = reset_user_password(request.email, request.new_password)
    if result["success"]:
        return {"success": True, "message": "Password reset successfully. Please sign in with your new password."}
    else:
        raise HTTPException(status_code=400, detail=result.get("error", "Password reset failed"))


# ============ OTP-Based Forgot Password Endpoints ============

@app.post("/api/auth/forgot-password", tags=["Authentication"])
async def forgot_password(request: ForgotPasswordRequest):
    """Request an OTP for password reset. Never reveals if email exists."""
    safe_message = "If the email is registered, an OTP has been sent."

    result = create_otp_record(request.email)
    print(f"🔑 OTP request for {request.email}: {result.get('success')}, reason={result.get('reason', 'N/A')}")

    if not result["success"]:
        reason = result.get("reason", "")
        if reason == "rate_limited":
            raise HTTPException(status_code=429, detail="Too many requests. Please try again later.")
        # For no_user or any other reason, return the safe message
        print(f"⚠️ OTP not created for {request.email} (reason: {reason})")
        return {"success": True, "message": safe_message}

    # Send OTP via email
    otp = result["otp"]
    print(f"📤 Sending OTP email to {request.email}...")
    email_result = send_otp_email(request.email, otp)
    print(f"📧 Email result: {email_result}")

    if not email_result.get("success"):
        print(f"❌ Email failed but OTP created for {request.email}")

    return {"success": True, "message": safe_message}


@app.post("/api/auth/verify-otp", tags=["Authentication"])
async def verify_otp(request: VerifyOtpRequest):
    """Verify the 6-digit OTP."""
    result = verify_otp_record(request.email, request.otp)
    if result["success"]:
        return {"success": True, "message": "OTP verified successfully."}
    else:
        raise HTTPException(status_code=400, detail=result.get("error", "OTP verification failed"))


@app.post("/api/auth/reset-password-otp", tags=["Authentication"])
async def reset_password_otp(request: ResetPasswordOtpRequest):
    """Set a new password after OTP verification."""
    import re
    pw = request.new_password
    if len(pw) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")
    if not re.search(r'[A-Z]', pw):
        raise HTTPException(status_code=400, detail="Password must contain at least one uppercase letter")
    if not re.search(r'[0-9]', pw):
        raise HTTPException(status_code=400, detail="Password must contain at least one number")
    if not re.search(r'[!@#$%^&*()_+\-=\[\]{};:\'"\\|,.<>\/?]', pw):
        raise HTTPException(status_code=400, detail="Password must contain at least one special character")

    result = reset_password_with_otp(request.email, request.new_password)
    if result["success"]:
        return {"success": True, "message": "Password reset successfully. Please sign in with your new password."}
    else:
        raise HTTPException(status_code=400, detail=result.get("error", "Password reset failed"))


@app.post("/api/auth/logout", tags=["Authentication"])
async def logout(authorization: Optional[str] = Header(None)):
    """Logout and invalidate session token"""
    if not authorization:
        raise HTTPException(status_code=401, detail="No authorization token provided")
    
    token = authorization[7:] if authorization.startswith("Bearer ") else authorization
    logout_user(token)
    
    return {"success": True, "message": "Logged out successfully"}


@app.get("/api/auth/profile", tags=["Authentication"])
async def get_profile(user = Depends(get_current_user)):
    """Get current user's profile"""
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    user_details = get_user_by_id(user["user_id"])
    if not user_details:
        raise HTTPException(status_code=404, detail="User not found")
    
    return {
        "success": True,
        "user": {
            "id": user_details["id"],
            "email": user_details["email"],
            "full_name": user_details["full_name"],
            "phone": user_details.get("phone"),
            "created_at": str(user_details["created_at"]) if user_details.get("created_at") else None,
            "last_login": str(user_details["last_login"]) if user_details.get("last_login") else None
        }
    }


@app.get("/api/auth/verify", tags=["Authentication"])
async def verify_token(user = Depends(get_current_user)):
    """Verify if the current token is valid"""
    if user:
        return {"valid": True, "user": user}
    return {"valid": False}


@app.get("/api/user/history", tags=["User"])
async def get_history(
    limit: int = Query(20, ge=1, le=100),
    user = Depends(get_current_user)
):
    """Get user's query history"""
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    history = get_query_history(user["user_id"], limit)
    
    # Convert datetime objects to strings
    for item in history:
        if item.get("created_at"):
            item["created_at"] = str(item["created_at"])
    
    return {"success": True, "history": history}


# ============ PDF Upload & Processing Endpoints ============

@app.post("/api/upload-pdf", tags=["PDF Processing"])
async def upload_and_process_pdf(
    pdf: UploadFile = File(...),
    question: Optional[str] = Query(None, description="Optional legal question about the PDF"),
    authorization: Optional[str] = Header(None)
):
    """
    Upload a legal PDF document for processing.
    
    The system will:
    1. Extract text from the PDF
    2. Detect the legal act, chapters, sections
    3. Structure them into searchable JSON (new_data.json)
    4. Index them for RAG retrieval
    5. If a question is provided: answer using both permanent + uploaded data
    6. If no question: auto-analyze the document
    """
    # Validate file type
    if not pdf.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")
    
    # Read PDF bytes
    pdf_bytes = await pdf.read()
    if len(pdf_bytes) < 100:
        raise HTTPException(status_code=400, detail="File appears to be empty or too small.")
    if len(pdf_bytes) > 50 * 1024 * 1024:  # 50MB limit
        raise HTTPException(status_code=400, detail="File size exceeds 50MB limit.")
    
    try:
        vs = get_initialized_vector_store()
        
        # Process the PDF through the full pipeline
        result = process_uploaded_pdf(
            pdf_bytes=pdf_bytes,
            filename=pdf.filename,
            vector_store=vs,
            question=question
        )
        
        if not result.get("success"):
            raise HTTPException(status_code=422, detail=result.get("error", "PDF processing failed"))
        
        # If the user asked a question, run the RAG engine with combined context
        if question and result.get("has_question"):
            engine = get_initialized_rag_engine()
            rag_result = engine.query(
                question=question,
                act_filter=result.get("act_code"),
                n_results=8  # Fetch more for combined context
            )
            
            # Save history if authenticated
            if authorization:
                token = authorization[7:] if authorization.startswith("Bearer ") else authorization
                current_user = validate_session(token)
                if current_user:
                    try:
                        save_query_history(
                            user_id=current_user["user_id"],
                            question=f"[PDF: {pdf.filename}] {question}",
                            answer=rag_result.get("answer", ""),
                            language="english",
                            act_filter=result.get("act_code")
                        )
                    except Exception:
                        pass
            
            return {
                "success": True,
                "processing": {
                    "act_name": result["act_name"],
                    "act_code": result["act_code"],
                    "year": result.get("year", ""),
                    "sections_found": result["sections_found"],
                    "sections_indexed": result["sections_indexed"]
                },
                "question": question,
                "answer": rag_result.get("answer", ""),
                "sources": rag_result.get("sources", []),
                "model": rag_result.get("model", "")
            }
        else:
            # No question — return document analysis
            return {
                "success": True,
                "processing": {
                    "act_name": result["act_name"],
                    "act_code": result["act_code"],
                    "year": result.get("year", ""),
                    "sections_found": result["sections_found"],
                    "sections_indexed": result["sections_indexed"]
                },
                "analysis": result.get("analysis", {}),
                "sections_preview": result.get("sections", [])[:10]
            }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF processing error: {str(e)}")


@app.get("/api/uploaded-data", tags=["PDF Processing"])
async def get_uploaded_data():
    """Get all data extracted from uploaded PDFs (new_data.json)"""
    data = load_new_data()
    # Group by act
    acts_summary = {}
    for entry in data:
        code = entry.get("act_code", "unknown")
        if code not in acts_summary:
            acts_summary[code] = {
                "act_name": entry.get("act_name", "Unknown"),
                "act_code": code,
                "sections_count": 0
            }
        acts_summary[code]["sections_count"] += 1
    
    return {
        "success": True,
        "total_entries": len(data),
        "acts": list(acts_summary.values()),
        "entries": data
    }


@app.delete("/api/uploaded-data", tags=["PDF Processing"])
async def clear_uploaded_data():
    """Clear all uploaded document data and its vector index"""
    from pdf_processor import save_new_data, NEW_DATA_FILE
    
    # Clear new_data.json
    save_new_data([])
    
    # Clear uploaded collection in vector store
    try:
        vs = get_initialized_vector_store()
        uploaded_col = vs.get_uploaded_collection()
        # Delete and recreate
        vs.client.delete_collection("uploaded_documents")
        vs._uploaded_collection = None
    except Exception as e:
        print(f"\u26a0\ufe0f Could not clear uploaded vector index: {e}")
    
    return {"success": True, "message": "Uploaded data and index cleared."}


# ============ Initialize Database on Startup ============

@app.on_event("startup")
async def startup_event():
    """Initialize database on application startup"""
    print("🔄 Initializing database...")
    init_database()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "api:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
