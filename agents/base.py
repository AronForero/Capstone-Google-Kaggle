from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, AsyncGenerator
import google.generativeai as genai
import os
import json
from config import Config

from google.adk.agents.base_agent import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events.event import Event
from google.adk.events.event_actions import EventActions
from google.genai import types
from pydantic import PrivateAttr

# Configure Gemini
if Config.GOOGLE_API_KEY:
    genai.configure(api_key=Config.GOOGLE_API_KEY)

class Agent(BaseAgent):
    # BaseAgent already has 'name' field.
    
    # We add a field to hold input data if we want to pass it via the instance
    # But for ADK runner, we might need to parse the user message.
    # Let's add a temporary holder for input data.
    _current_input: Any = PrivateAttr(default=None)

    def set_input(self, input_data: Any):
        self._current_input = input_data

    @abstractmethod
    def execute(self, input_data: Any) -> Any:
        pass

    async def _run_async_impl(
        self, ctx: InvocationContext
    ) -> AsyncGenerator[Event, None]:
        # Bridge ADK run to our execute method
        
        # Try to get input from _current_input first
        input_data = self._current_input
        
        # If not set, try to parse from the last message in history (if available)
        # For now, we rely on set_input being called or input being passed via a side channel
        # because accessing history from ctx is complex without more ADK knowledge.
        
        if input_data is None:
             # Fallback: try to read from a global or assume empty dict
             input_data = {}

        # Run synchronous execute
        # In a real async app, we should run this in a thread pool if it blocks
        result = self.execute(input_data)
        
        # Create an event with the result
        # We wrap the result in a way that looks like content or just custom action
        # For logging purposes, we want the result to be visible.
        
        # Convert result to string for content
        result_str = str(result)
        content = types.Content(parts=[types.Part(text=result_str)])
        
        event = Event(
            invocation_id=ctx.invocation_id,
            author=self.name,
            content=content
        )
        yield event

class LlmAgent(Agent):
    instruction: str
    output_key: str
    model_name: str = "gemini-2.5-flash"
    _model: Any = PrivateAttr()

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self._model = genai.GenerativeModel(self.model_name)

    def execute(self, input_data: Any) -> Dict[str, Any]:
        # Construct prompt
        prompt = f"{self.instruction}\n\nInput: {input_data}"
        
        try:
            response = self._model.generate_content(prompt)
            text = response.text
            
            # Try to parse JSON if expected
            try:
                # Clean markdown code blocks if present
                if "```json" in text:
                    text = text.split("```json")[1].split("```")[0].strip()
                elif "```" in text:
                    text = text.split("```")[1].split("```")[0].strip()
                
                result = json.loads(text)
            except json.JSONDecodeError:
                result = text
                
            return {self.output_key: result}
        except Exception as e:
            print(f"Error in {self.name}: {e}")
            return {self.output_key: None}

class SequentialAgent(Agent):
    steps: List[Agent]

    def execute(self, input_data: Any) -> Any:
        current_data = input_data
        for step in self.steps:
            # print(f"Executing step: {step.name}") # ADK LoggingPlugin should handle this if we ran them via ADK
            # But here we are running them synchronously via execute()
            # So LoggingPlugin won't see sub-agents unless we manually trigger or use run_async
            
            # For now, we keep the synchronous execution. 
            # The LoggingPlugin will see the ROOT agent start/end.
            # To see sub-agents, we would need to refactor this loop to use ADK's runner or manual callbacks.
            
            result = step.execute(current_data)
            
            if isinstance(result, dict) and isinstance(current_data, dict):
                current_data.update(result)
            else:
                if isinstance(result, dict):
                    if not isinstance(current_data, dict):
                        current_data = result
                    else:
                        current_data.update(result)
        return current_data
