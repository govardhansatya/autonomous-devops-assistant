"""LLM model instances for the agent."""
from langchain_core.language_models.fake_chat_models import FakeChatModel
from langchain_core.messages import AIMessage
from src.config import settings
import logging

logger = logging.getLogger(__name__)

# Fallback to mock if keys are missing/invalid
try:
    from langchain_google_genai import ChatGoogleGenerativeAI
    from langchain_groq import ChatGroq
    
    # Initialize Gemini
    if settings.GOOGLE_API_KEY and len(settings.GOOGLE_API_KEY) > 20:
        try:
            gemini_llm = ChatGoogleGenerativeAI(
                model="gemini-1.5-pro",
                google_api_key=settings.GOOGLE_API_KEY,
                temperature=0.2,
            )
            logger.info("✓ Gemini LLM initialized")
        except Exception as e:
            logger.warning(f"⚠️ Gemini init failed: {e}. Using mock LLM.")
            gemini_llm = FakeChatModel(responses=[AIMessage(content="Mock Gemini: I analyzed the tools and data. Please configure a valid GOOGLE_API_KEY.")])
    else:
        logger.info("ℹ️ No valid GOOGLE_API_KEY. Using mock Gemini.")
        gemini_llm = FakeChatModel(responses=[AIMessage(content="Mock Gemini: I analyzed the tools and data. Please configure a valid GOOGLE_API_KEY.")])
    
    # Initialize Groq
    if settings.GROQ_API_KEY and len(settings.GROQ_API_KEY) > 20:
        try:
            groq_llm = ChatGroq(
                model="llama3-70b-8192",
                groq_api_key=settings.GROQ_API_KEY,
                temperature=0,
            )
            logger.info("✓ Groq LLM initialized")
        except Exception as e:
            logger.warning(f"⚠️ Groq init failed: {e}. Using mock LLM.")
            groq_llm = FakeChatModel(responses=[AIMessage(content="Mock Groq: Summary with next steps. Please configure a valid GROQ_API_KEY.")])
    else:
        logger.info("ℹ️ No valid GROQ_API_KEY. Using mock Groq.")
        groq_llm = FakeChatModel(responses=[AIMessage(content="Mock Groq: Summary with next steps. Please configure a valid GROQ_API_KEY.")])
        
except ImportError as e:
    logger.error(f"❌ Failed to import LLM libraries: {e}")
    gemini_llm = FakeChatModel(responses=[AIMessage(content="Mock Gemini (import failed). Install langchain-google-genai.")])
    groq_llm = FakeChatModel(responses=[AIMessage(content="Mock Groq (import failed). Install langchain-groq.")])
