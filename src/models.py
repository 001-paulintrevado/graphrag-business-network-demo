from pydantic import BaseModel, Field
from typing import Optional


class Person(BaseModel):
    id: str
    name: str
    title: Optional[str] = None
    company: Optional[str] = None
    bio: Optional[str] = None


class Company(BaseModel):
    id: str
    name: str
    industry: Optional[str] = None
    description: Optional[str] = None


class Relationship(BaseModel):
    person1_id: str
    person1_name: str
    person2_id: str
    person2_name: str
    relationship_type: str
    context: Optional[str] = None
    source_url: Optional[str] = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class PersonCompany(BaseModel):
    person_id: str
    company_id: str
    role: Optional[str] = None
    since_year: Optional[int] = None


class Article(BaseModel):
    id: str
    url: str
    title: Optional[str] = None
    content: str


class ExtractionResult(BaseModel):
    persons: list[Person] = Field(default_factory=list)
    companies: list[Company] = Field(default_factory=list)
    relationships: list[Relationship] = Field(default_factory=list)
    person_companies: list[PersonCompany] = Field(default_factory=list)
    articles: list[Article] = Field(default_factory=list)
