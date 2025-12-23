"""
Wrapper for Google Gemini generative AI models.
"""
from typing import Callable, Awaitable, Optional, AsyncIterator
import google.generativeai as genai
import asyncio

from app.config import cfg
from app.core.logger import setup_logger
from app.exceptions import LLMError

logger = setup_logger(__name__)


class GeminiLLM:
    """
    Thin wrapper around Google Gemini generative models.
    
    Provides async-safe invocation and streaming capabilities for Gemini models.
    Uses the official Google Generative AI Python SDK.
    """
    
    def __init__(
        self,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        temperature: float = 0.7,
        top_p: float = 0.95,
        top_k: int = 40,
        max_output_tokens: Optional[int] = None
    ):
        """
        Initialize the Gemini LLM wrapper.
        
        Args:
            model: Model name (e.g., "gemini-2.5-flash")
            api_key: Google API key (defaults to config)
            temperature: Sampling temperature (0.0-1.0)
            top_p: Nucleus sampling parameter
            top_k: Top-k sampling parameter
            max_output_tokens: Maximum tokens to generate
        
        Raises:
            LLMError: If initialization fails
        """
        self.api_key = api_key or cfg.google_api_key
        self.model_name = model or cfg.routing_model
        
        if not self.api_key:
            raise LLMError(
                "initialization",
                ValueError("GOOGLE_API_KEY not configured")
            )
        
        logger.info(
            "Initializing Gemini LLM",
            extra={
                "model": self.model_name,
                "temperature": temperature
            }
        )
        
        try:
            # Configure the SDK
            genai.configure(api_key=self.api_key)
            
            # Generation config
            self.generation_config = {
                "temperature": temperature,
                "top_p": top_p,
                "top_k": top_k,
            }
            
            if max_output_tokens:
                self.generation_config["max_output_tokens"] = max_output_tokens
            
            # Create model instance
            self.model = genai.GenerativeModel(
                model_name=f"models/{self.model_name}",
                generation_config=self.generation_config
            )
            
            logger.info(f"Gemini LLM initialized: {self.model_name}")
            
        except Exception as e:
            logger.error(f"Failed to initialize Gemini LLM: {e}")
            raise LLMError("initialization", e)
    
    async def ainvoke(self, prompt: str) -> str:
        """
        Asynchronously generate content from a prompt.
        
        Streams chunks internally and returns the complete text.
        
        Args:
            prompt: The input prompt
        
        Returns:
            Generated text response
        
        Raises:
            LLMError: If generation fails
        """
        if not prompt or not prompt.strip():
            logger.warning("Empty prompt provided to ainvoke")
            return ""
        
        result_text = ""
        loop = asyncio.get_event_loop()
        
        def sync_generate():
            """Synchronous generation wrapper for thread executor."""
            nonlocal result_text
            
            try:
                response = self.model.generate_content(
                    prompt,
                    stream=True
                )
                
                for chunk in response:
                    if hasattr(chunk, "text") and chunk.text:
                        result_text += chunk.text
                
            except Exception as e:
                logger.error(f"Generation failed: {e}")
                raise LLMError("generate_content", e)
        
        try:
            await loop.run_in_executor(None, sync_generate)
            
            logger.debug(
                f"Generated {len(result_text)} characters",
                extra={"prompt_length": len(prompt)}
            )
            
            return result_text
            
        except Exception as e:
            logger.error(f"ainvoke failed: {e}")
            raise LLMError("ainvoke", e)
    
    async def astream(
        self,
        prompt: str,
        send_chunk: Callable[[str], Awaitable[None]]
    ) -> None:
        """
        Stream generated content token by token.
        
        Args:
            prompt: The input prompt
            send_chunk: Async callback to send each token chunk
        
        Raises:
            LLMError: If streaming fails
        """
        if not prompt or not prompt.strip():
            logger.warning("Empty prompt provided to astream")
            return
        
        loop = asyncio.get_event_loop()
        chunk_count = 0
        
        def sync_stream():
            """Synchronous streaming wrapper for thread executor."""
            nonlocal chunk_count
            
            try:
                response = self.model.generate_content(
                    prompt,
                    stream=True
                )
                
                for chunk in response:
                    if hasattr(chunk, "text") and chunk.text:
                        chunk_count += 1
                        # Schedule the async callback in the event loop
                        asyncio.run_coroutine_threadsafe(
                            send_chunk(chunk.text),
                            loop
                        )
                
            except Exception as e:
                logger.error(f"Streaming failed: {e}")
                raise LLMError("stream_content", e)
        
        try:
            await loop.run_in_executor(None, sync_stream)
            
            logger.debug(
                f"Streamed {chunk_count} chunks",
                extra={"prompt_length": len(prompt)}
            )
            
        except Exception as e:
            logger.error(f"astream failed: {e}")
            raise LLMError("astream", e)
    
    async def agenerate_with_retry(
        self,
        prompt: str,
        max_retries: int = 3,
        retry_delay: float = 1.0
    ) -> str:
        """
        Generate content with automatic retries on failure.
        
        Args:
            prompt: The input prompt
            max_retries: Maximum number of retry attempts
            retry_delay: Delay between retries in seconds
        
        Returns:
            Generated text response
        
        Raises:
            LLMError: If all retries fail
        """
        last_error = None
        
        for attempt in range(max_retries):
            try:
                return await self.ainvoke(prompt)
                
            except LLMError as e:
                last_error = e
                
                if attempt < max_retries - 1:
                    logger.warning(
                        f"Generation attempt {attempt + 1} failed, retrying...",
                        extra={"error": str(e)}
                    )
                    await asyncio.sleep(retry_delay)
                else:
                    logger.error(
                        f"All {max_retries} generation attempts failed"
                    )
        
        raise last_error or LLMError("agenerate_with_retry", None)
