from pydantic import BaseModel, Field

class RunRequest(BaseModel):
    objective: str = "Analyse uploaded documents and produce an ESG report"
    company: str = ""
    questions: list[str] = Field(default_factory=list, max_length=1000)
    frameworks: list[str] = ["BRSR", "GRI"]
    urls: list[str] = Field(default_factory=list, max_length=5)
    use_web: bool = False
