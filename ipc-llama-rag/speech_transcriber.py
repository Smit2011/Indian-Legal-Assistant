"""
Speech Transcription Module for Indian Legal Assistant
Uses OpenAI Whisper API for accurate multilingual speech-to-text
"""
import os
from openai import OpenAI
from dotenv import load_dotenv
from typing import Optional
import tempfile
from pathlib import Path

# Load environment variables
load_dotenv()


class SpeechTranscriber:
    """Handles speech-to-text transcription using OpenAI Whisper"""
    
    def __init__(self):
        """Initialize the transcriber with OpenAI API key"""
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not found in environment variables")
        
        self.client = OpenAI(api_key=api_key)
        print("✅ Speech Transcriber initialized with OpenAI Whisper")
    
    def transcribe_audio(
        self, 
        audio_file_path: str,
        language: Optional[str] = None
    ) -> dict:
        """
        Transcribe audio file to text using OpenAI Whisper
        
        Args:
            audio_file_path: Path to the audio file
            language: Optional language code (en, hi, gu). If None, auto-detects.
            
        Returns:
            Dictionary with transcription result
        """
        # Map our language codes to Whisper codes
        lang_map = {
            "english": "en",
            "hindi": "hi", 
            "gujarati": "gu",
            "en": "en",
            "hi": "hi",
            "gu": "gu"
        }
        
        whisper_lang = lang_map.get(language) if language else None
        
        try:
            with open(audio_file_path, "rb") as audio_file:
                # Use Whisper API for transcription
                transcript = self.client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file,
                    language=whisper_lang,  # None = auto-detect
                    response_format="verbose_json"
                )
            
            # Detect language from response
            detected_lang = getattr(transcript, 'language', 'en')
            lang_names = {
                'en': 'english',
                'hi': 'hindi',
                'gu': 'gujarati'
            }
            
            return {
                "success": True,
                "text": transcript.text,
                "language": lang_names.get(detected_lang, detected_lang),
                "duration": getattr(transcript, 'duration', None)
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "text": "",
                "language": None
            }
    
    def transcribe_bytes(
        self,
        audio_bytes: bytes,
        filename: str = "audio.webm",
        language: Optional[str] = None
    ) -> dict:
        """
        Transcribe audio from bytes
        
        Args:
            audio_bytes: Raw audio bytes
            filename: Original filename (for format detection)
            language: Optional language code
            
        Returns:
            Dictionary with transcription result
        """
        # Get file extension
        ext = Path(filename).suffix or ".webm"
        
        # Write to temporary file
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp_file:
            tmp_file.write(audio_bytes)
            tmp_path = tmp_file.name
        
        try:
            result = self.transcribe_audio(tmp_path, language)
            return result
        finally:
            # Clean up temp file
            try:
                os.unlink(tmp_path)
            except:
                pass


# Singleton instance
_transcriber_instance: Optional[SpeechTranscriber] = None


def get_transcriber() -> SpeechTranscriber:
    """Get or create the transcriber singleton"""
    global _transcriber_instance
    if _transcriber_instance is None:
        _transcriber_instance = SpeechTranscriber()
    return _transcriber_instance


if __name__ == "__main__":
    # Test the transcriber
    try:
        transcriber = get_transcriber()
        print("Transcriber ready!")
    except Exception as e:
        print(f"Error: {e}")
