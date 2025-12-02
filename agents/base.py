from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
import google.generativeai as genai
import os
import json
from config import Config

# Configure Gemini
if Config.GOOGLE_API_KEY:
    genai.configure(api_key=Config.GOOGLE_API_KEY)

class Agent(ABC):
    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def execute(self, input_data: Any) -> Any:
        pass

class LlmAgent(Agent):
    def __init__(self, name: str, instruction: str, output_key: str, model_name: str = "gemini-2.5-flash"):
        super().__init__(name)
        self.instruction = instruction
        self.output_key = output_key
        self.model = genai.GenerativeModel(model_name)

    def execute(self, input_data: Any) -> Dict[str, Any]:
        # Construct prompt
        prompt = f"{self.instruction}\n\nInput: {input_data}"
        
        try:
            response = self.model.generate_content(prompt)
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
    def __init__(self, name: str, steps: List[Agent]):
        super().__init__(name)
        self.steps = steps

    def execute(self, input_data: Any) -> Any:
        current_data = input_data
        for step in self.steps:
            print(f"Executing step: {step.name}")
            # If step is a tool/function wrapper, it might return direct data
            # If it's an Agent, it returns a dict usually
            result = step.execute(current_data)
            
            if isinstance(result, dict) and isinstance(current_data, dict):
                current_data.update(result)
            else:
                # If result is not a dict, or current_data is not a dict, 
                # we might need to decide how to pass data. 
                # For this specific project, we assume a shared context (dict) is passed along.
                if isinstance(result, dict):
                    if not isinstance(current_data, dict):
                        current_data = result
                    else:
                        current_data.update(result)
        return current_data
