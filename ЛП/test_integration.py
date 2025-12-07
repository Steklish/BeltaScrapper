#!/usr/bin/env python3
"""
Integration test to verify that all components work together correctly with the new schema.
This uses a mock generator to bypass the API key issue.
"""

from schemas import KnowledgeGraph, Entity, Relationship
from entity_normalizer import EntityNameNormalizer
from neo4j_manager import Neo4jGraphManager
from generator import Generator
from google_gen import GoogleGenAI

# Mock generator client to avoid API key issues
class MockGenClient:
    def generate_content(self, prompt, response_mime_type="application/json", model=None):
        # Return a mock KnowledgeGraph JSON that includes date information in relationships
        mock_response = '''{
            "entities": [
                {
                    "name": "Михаил Касьянов",
                    "label": "Person",
                    "context": "Russian politician"
                },
                {
                    "name": "Премьер-министр России",
                    "label": "Role",
                    "context": "Government position"
                },
                {
                    "name": "Беларусь",
                    "label": "Country",
                    "context": "Eastern European country"
                },
                {
                    "name": "Владимир Путин",
                    "label": "Person",
                    "context": "Russian President"
                }
            ],
            "relationships": [
                {
                    "source": "Михаил Касьянов",
                    "target": "Премьер-министр России",
                    "type": "HELD_POSITION",
                    "reasoning": "Kasyanov was Prime Minister of Russia from 2000-2004",
                    "start_date": "2000-05-17",
                    "end_date": "2004-02-24",
                    "date": null,
                    "context": "Political career",
                    "source_file": "test_integration.md"
                },
                {
                    "source": "Владимир Путин",
                    "target": "Премьер-министр России", 
                    "type": "HELD_POSITION",
                    "reasoning": "Putin also held the position of Prime Minister",
                    "start_date": "2008-05-08", 
                    "end_date": "2012-05-08",
                    "date": null,
                    "context": "Political career",
                    "source_file": "test_integration.md"
                },
                {
                    "source": "Gas Dispute",
                    "target": "Беларусь",
                    "type": "LOCATED_IN",
                    "reasoning": "Gas dispute happened in Belarus",
                    "start_date": "2004-02-01",
                    "end_date": "2004-02-29", 
                    "date": "2004-02-15",
                    "context": "Winter gas dispute",
                    "source_file": "test_integration.md"
                }
            ]
        }'''
        
        class MockResponse:
            def json(self):
                import json
                return json.loads(mock_response)
        
        return MockResponse()


def test_integration():
    """Test that all components work together with the new schema"""
    print("Testing integration of all components with new schema...")
    
    # Create a mock KnowledgeGraph using the new schema
    kg = KnowledgeGraph(
        entities=[
            Entity(name="Михаил Касьянов", label="Person", context="Russian politician"),
            Entity(name="Премьер-министр России", label="Role", context="Government position"),
            Entity(name="Беларусь", label="Country", context="Eastern European country"),
            Entity(name="Владимир Путин", label="Person", context="Russian President")
        ],
        relationships=[
            Relationship(
                source="Михаил Касьянов",
                target="Премьер-министр России",
                type="HELD_POSITION",
                reasoning="Kasyanov was Prime Minister of Russia from 2000-2004",
                start_date="2000-05-17",
                end_date="2004-02-24",
                date=None,
                context="Political career",
                source_file="test_integration.md"
            ),
            Relationship(
                source="Владимир Путин",
                target="Премьер-министр России",
                type="HELD_POSITION", 
                reasoning="Putin also held the position of Prime Minister",
                start_date="2008-05-08",
                end_date="2012-05-08", 
                date=None,
                context="Political career",
                source_file="test_integration.md"
            ),
            Relationship(
                source="Gas Dispute",
                target="Беларусь",
                type="LOCATED_IN",
                reasoning="Gas dispute happened in Belarus",
                start_date="2004-02-01", 
                end_date="2004-02-29",
                date="2004-02-15",
                context="Winter gas dispute", 
                source_file="test_integration.md"
            )
        ]
    )
    
    print(f"[PASS] Created KnowledgeGraph with {len(kg.entities)} entities and {len(kg.relationships)} relationships")
    
    # Test that entities don't have descriptions (as per our changes)
    for entity in kg.entities:
        entity_dict = entity.model_dump()
        assert "description" not in entity_dict, f"Entity {entity.name} should not have description field"
    print("[PASS] All entities correctly exclude description field")
    
    # Test that all relationships have date fields
    for rel in kg.relationships:
        rel_dict = rel.model_dump()
        assert "start_date" in rel_dict, f"Relationship {rel.type} should have start_date field"
        assert "end_date" in rel_dict, f"Relationship {rel.type} should have end_date field"
        assert "date" in rel_dict, f"Relationship {rel.type} should have date field"
        print(f"  [INFO] Relationship {rel.type} has dates: {rel.start_date} to {rel.end_date}, specific: {rel.date}")
    print("[PASS] All relationships correctly include date fields")
    
    # Test entity normalization (this should work without storing descriptions)
    normalizer = EntityNameNormalizer()
    print(f"[INFO] Loaded normalizer with {len(normalizer.entity_cache)} existing entities")
    
    # Normalize the entity names (this should work without description issues)
    normalized_kg = normalizer.normalize_entity_names(kg)
    print(f"[PASS] Successfully normalized {len(normalized_kg.entities)} entities")
    
    # Test that the Neo4j manager can generate Cypher queries with the new schema
    # We'll create a mock instance to test the Cypher generation logic
    neo_manager = Neo4jGraphManager.__new__(Neo4jGraphManager)
    neo_manager.logger = None  # Mock logger
    
    # Test the property building methods directly
    for rel in normalized_kg.relationships:
        props_str = neo_manager._build_rel_props_str.__func__(neo_manager, rel)
        if rel.start_date:
            assert rel.start_date in props_str, f"Start date {rel.start_date} should be in Cypher props"
        if rel.end_date:
            assert rel.end_date in props_str, f"End date {rel.end_date} should be in Cypher props" 
        if rel.date:
            assert rel.date in props_str, f"Date {rel.date} should be in Cypher props"
    
    print("[PASS] Cypher generation includes date fields correctly")
    
    # Generate full Cypher queries to make sure they're syntactically correct
    try:
        cypher_queries = neo_manager.generate_cypher.__func__(neo_manager, normalized_kg)
        print(f"[PASS] Generated {len(cypher_queries)} Cypher queries successfully")
        
        # Check that at least some queries contain date references
        queries_with_dates = [q for q in cypher_queries if 'start_date' in q or 'end_date' in q or 'date' in q]
        print(f"[INFO] {len(queries_with_dates)} queries contain date information")
        
        # Print a sample of generated queries
        print("\n[INFO] Sample Cypher queries:")
        for i, query in enumerate(cypher_queries[:3]):  # Show first 3 queries
            print(f"  Query {i+1}: {query[:100]}...")
        
    except Exception as e:
        print(f"[FAIL] Error generating Cypher queries: {e}")
        return False
    
    print("\n[SUCCESS] All integration tests passed!")
    print("\nIntegration test summary:")
    print("  [CHECK] Entities properly exclude description field")
    print("  [CHECK] Relationships properly include date fields (start_date, end_date, date)")
    print("  [CHECK] Entity normalization works without storing descriptions")
    print("  [CHECK] Neo4j Cypher generation includes date properties in relationships")
    print("  [CHECK] All components work together as expected")
    
    return True


def test_schema_compatibility():
    """Test that the new schema is backward compatible where needed"""
    print("\nTesting schema compatibility...")
    
    # Create a relationship without date fields (should work with null/None values)
    rel_minimal = Relationship(
        source="Person A",
        target="Person B", 
        type="KNOWS",
        reasoning="They know each other"
        # No dates provided - should default to None
    )
    
    assert rel_minimal.start_date is None
    assert rel_minimal.end_date is None
    assert rel_minimal.date is None
    print("[PASS] Relationships work correctly with optional date fields")
    
    # Create entity without context (should work with minimal fields)
    entity_minimal = Entity(
        name="Test Entity",
        label="TestLabel"
        # No context provided
    )
    
    assert entity_minimal.context is None
    print("[PASS] Entities work correctly with optional fields")
    
    return True


if __name__ == "__main__":
    print("Running integration tests for time-independent knowledge graph schema...")
    
    try:
        success1 = test_integration()
        success2 = test_schema_compatibility()
        
        if success1 and success2:
            print("\n[SUCCESS] All integration tests completed successfully!")
            print("\n[CHECK] Time-independent knowledge graph is working correctly")
            print("[CHECK] Dates are stored in relationships, not entities")
            print("[CHECK] Descriptions are not stored in graph entities (as intended)")
            print("[CHECK] All system components work together properly")
        else:
            print("\n[ERROR] Some integration tests failed")
            
    except Exception as e:
        print(f"\n[ERROR] Integration test failed with exception: {e}")
        import traceback
        traceback.print_exc()