# Time-Independent Knowledge Graph Schema

This project has been updated to support a time-independent knowledge graph where temporal information is stored in relationships rather than entities.

## Key Changes Made

### 1. Schema Updates

#### Entity Schema
- **Removed**: `description` field (descriptions should be stored in a separate glossary)
- **Kept**: `name`, `label`, `context` fields
- **Result**: Entities now contain only time-independent information

#### Relationship Schema  
- **Added**: `start_date`, `end_date`, `date` fields for temporal information
- **Kept**: `source`, `target`, `type`, `reasoning`, `source_file`, `context` fields
- **Result**: All time-sensitive information is stored in relationships

### 2. Processing Updates

#### Neo4j Manager (`neo4j_manager.py`)
- Updated to store date properties in relationships, not entities
- Modified Cypher query generation to include temporal fields in relationships
- Removed description handling from entity property building

#### Entity Normalizer (`entity_normalizer.py`)
- Removed description storage from SQLite entities table
- Updated normalization process to ignore descriptions
- Simplified context matching (no longer returns descriptions)

#### Parser (`parse.py`)
- Updated LLM instructions to emphasize storing dates in relationships
- Added guidance for LLM to use `start_date`, `end_date`, and `date` fields
- Removed description context from entity processing

### 3. Benefits of Time-Independent Design

#### Query Flexibility
```cypher
// Find positions held during a specific period
MATCH (p:Person)-[r:HELD_POSITION]->(role:Role) 
WHERE r.start_date <= '2004-12-31' AND r.end_date >= '2004-01-01'

// Find current positions (no end date)
MATCH (p:Person)-[r:HELD_POSITION]->(role:Role) 
WHERE r.end_date IS NULL

// Find events in 2004
MATCH (e:Event)-[r:LOCATED_IN]->(c:Country) 
WHERE r.start_date >= '2004-01-01' AND r.start_date <= '2004-12-31'
```

#### Stable Entities
- People, organizations, and concepts remain consistent regardless of time
- No need to update entity properties when temporal information changes
- Cleaner separation between identity and temporal relationships

#### Historical Tracking
- Multiple relationships can represent different time periods for the same connection
- Easy to track changes in roles, locations, and relationships over time
- Complete historical record preserved

## Usage

The knowledge graph now expects LLMs to generate:

```python
# Example relationship with temporal data
Relationship(
    source="Mikhail Kasyanov",
    target="Prime Minister of Russia", 
    type="HELD_POSITION",
    reasoning="Kasyanov was Prime Minister of Russia from 2000-2004",
    start_date="2000-05-17",    # When the relationship started
    end_date="2004-02-24",      # When the relationship ended  
    date="2002-06-15",          # Specific date for one-time events
    context="Political career",
    source_file="document.txt"
)
```

## Files Modified

- `schemas.py` - Updated Entity and Relationship models
- `neo4j_manager.py` - Updated Cypher generation and property handling
- `entity_normalizer.py` - Updated entity normalization and storage
- `parse.py` - Updated LLM instructions and processing logic
- `test_schema_changes.py` - Verification tests for schema changes
- `test_integration.py` - Integration tests for all components
- `demo_new_schema.py` - Demonstration of the new schema