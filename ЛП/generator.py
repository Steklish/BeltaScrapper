import json
import time
import re
import logging
from typing import Type, TypeVar, Optional, Any, List, Dict
from functools import wraps
from pydantic import BaseModel, ValidationError

# Assuming OpenRouterGenAI is in a file named open_router_gen.py
# or is defined in the same scope.
from open_router_gen import OpenRouterGenAI
from logger_config import get_logger

RETRIES_COUNT = 8
logger = get_logger(__name__)

T = TypeVar("T", bound=BaseModel)

def measure_time(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        result = func(*args, **kwargs)
        end = time.perf_counter()
        logger.info(f"{func.__name__} took {end - start:.6f} seconds")
        return result
    return wrapper

class Generator:
    """
    A class to generate instances of Pydantic models by instructing an LLM.
    """

    def __init__(self, client: Optional[Any] = None):
        """
        Initializes the generator.
        
        Args:
            client: An instance of OpenRouterGenAI. If None, one is created.
        """
        self.client = client if client else OpenRouterGenAI()
        logger.info(f"Generator initialized with model: {self.client.get_model()}")

    def _clean_json_response(self, text_response: str) -> str:
        """
         robustly extracts JSON object from text, handling Markdown code blocks.
        """
        # 1. Remove Markdown code blocks (```json ... ```)
        text_response = re.sub(r'```json\s*', '', text_response)
        text_response = re.sub(r'```\s*', '', text_response)
        
        # 2. Find the outer-most braces
        start_index = text_response.find("{")
        end_index = text_response.rfind("}")

        if start_index != -1 and end_index != -1 and end_index > start_index:
            return text_response[start_index : end_index + 1]

        raise ValueError("No JSON object found in the response.")

    @measure_time
    def generate_one_shot(
        self,
        pydantic_model: Type[T],
        prompt: Optional[str] = None,
        language: Optional[str] = None,
        retries: int = RETRIES_COUNT,
        system_prompt_override: str = "",
        temperature: float = 0.7
    ) -> T:
        """
        Generates a Pydantic instance. Includes Self-Correction logic.
        """
        schema_json = json.dumps(pydantic_model.model_json_schema(), indent=2)
        
        # Base System Prompt
        system_prompt = (
            "You are a strict JSON generation API. \n"
            "Output ONLY valid JSON. \n"
            "Do not output markdown blocks, comments, or conversational text."
        )
        if system_prompt_override:
            system_prompt = system_prompt_override

        # Construct User Prompt
        description = prompt if prompt else "Generate a creative, random example."
        lang_instruction = f"All string values must be in {language}." if language else ""
        
        initial_user_prompt = f"""
Target JSON Schema:
{schema_json}

Instructions:
1. {description}
2. {lang_instruction}
3. Strict Adherence to the Schema is required.
"""
        
        # We maintain a temporary message history for the retry loop (Reflexion)
        # This allows us to send error context back to the model.
        # We adapt the history structure based on what OpenRouterGenAI expects.
        # Assuming the improved OpenRouterGenAI accepts a simple list of dicts via 'payload'
        # or we manually construct the 'user' string for subsequent attempts.
        
        # For simplicity with the provided client class, we will append errors to the prompt 
        # or use the 'payload' object if your client supports it. 
        # Here, I will simulate a conversation history object.
        
        class MessagePayload:
            def __init__(self):
                self.messages = []
            def add(self, role, content):
                self.messages.append(type('obj', (object,), {'role': role, 'content': content}))

        history = MessagePayload()
        history.add("user", initial_user_prompt)

        for i in range(retries):
            logger.info(f"Attempt {i + 1}/{retries} for {pydantic_model.__name__}")
            
            try:
                # Call the API
                response_text = self.client.complete(
                    system_prompt=system_prompt,
                    payload=history, # Pass the history so the model sees previous errors
                    temperature=temperature,
                    max_tokens=2048
                )

                # Clean and Parse
                cleaned_json = self._clean_json_response(response_text)
                parsed_data = json.loads(cleaned_json)
                
                # Validation
                instance = pydantic_model(**parsed_data)
                return instance

                
            except ValidationError as e:
                error_msg = f"Schema Validation Failed: {e.errors()}"
                logger.warning(error_msg)
                
                # Add the AI's bad response and the schema error to history
                history.add("assistant", response_text) # type: ignore
                history.add("user", f"The JSON matched the syntax but failed schema validation. Errors: {e}. Fix the data structure.")

            except (json.JSONDecodeError, ValueError) as e:
                error_msg = f"JSON Parsing Failed: {str(e)}. Response was: {cleaned_json if 'cleaned_json' in locals() else response_text}" # type: ignore
                logger.warning(error_msg)
                
                # Add the AI's bad response and our error message to history
                history.add("assistant", response_text) # type: ignore
                history.add("user", f"Your response was not valid JSON. Error: {e}. Fix the formatting and try again.")

            except Exception as e:
                logger.error(f"Unexpected error: {e}")
                # For network errors, we might just sleep and retry without updating history
                time.sleep(1)

        raise Exception(f"Failed to generate valid {pydantic_model.__name__} after {retries} attempts.")


# Example Usage
if __name__ == "__main__":
    # Define a simple model for testing
    class RPGItem(BaseModel):
        name: str
        damage: int
        is_magic: bool

    gen = Generator()
    
    try:
        item = gen.generate_one_shot(
            RPGItem, 
            prompt="A legendary fire sword", 
            language="Spanish"
        )
        logger.info("\nSUCCESS:")
        logger.info(item.model_dump_json(indent=2))
    except Exception as e:
        logger.error(f"FAILED: {e}")