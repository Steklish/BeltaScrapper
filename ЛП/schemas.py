from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field, ConfigDict

class Entity(BaseModel):
    name: str = Field(description="Unique identifier (e.g., 'Mikhail Kasyanov', 'Prime Minister').")
    label: str = Field(description="Type: Person, Organization, Role, Country, Event.")
    # Specific fields for entity properties
    context: Optional[str] = Field(default=None, description="Context of the entity (e.g., 'political background').")
    description: Optional[str] = Field(default=None, description="Description of the entity (e.g., 'former prime minister').")

class Relationship(BaseModel):
    source: str = Field(description="Name of the source entity.")
    target: str = Field(description="Name of the target entity.")
    type: str = Field(description="Relationship type (e.g., HELD_POSITION, LOCATED_IN).")

    # Specific fields for relationship properties
    reasoning: Optional[str] = Field(default=None, description="Brief explanation of why this relationship exists.")
    source_file: Optional[str] = Field(default=None, description="Name of the file this relationship was extracted from.")
    context: Optional[str] = Field(default=None, description="Context of the relationship (e.g., 'Winter Gas Dispute').")

class KnowledgeGraph(BaseModel):
    entities: List[Entity]
    relationships: List[Relationship]
