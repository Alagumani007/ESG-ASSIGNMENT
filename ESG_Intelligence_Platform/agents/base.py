"""Common agent contract: name, description, tools, input keys, typed output and a run function."""
from dataclasses import dataclass
from typing import Callable
from pydantic import BaseModel

@dataclass
class AgentSpec:
    name: str
    description: str
    tools: list[str]
    inputs: list[str]
    output_model: type[BaseModel]
    run: Callable[[dict], BaseModel]
    order: int = 0

    def describe(self) -> dict:
        return {"name": self.name, "description": self.description, "tools": self.tools, "inputs": self.inputs,
                "output_schema": self.output_model.model_json_schema()}
