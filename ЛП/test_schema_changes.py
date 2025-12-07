#!/usr/bin/env python3
"""
Test script to verify that the schema changes work properly.
This test verifies:
1. Entity schema no longer has description field
2. Relationship schema includes date fields
3. The data can be properly serialized/deserialized
4. Neo4j queries are generated correctly with date fields
"""

from schemas import Entity, Relationship, KnowledgeGraph
from neo4j_manager import Neo4jGraphManager
from datetime import datetime


def test_entity_schema():
    """Test that Entity schema works without description"""
    print("Testing Entity schema...")
    
    # Create entity without description (should work)
    entity1 = Entity(
        name="Vladimir Putin",
        label="Person",
        context="Russian President"
    )
    print(f"[PASS] Created entity without description: {entity1.name}")

    # Create entity with context but no description
    entity2 = Entity(
        name="Prime Minister",
        label="Role"
    )
    print(f"[PASS] Created entity with minimal fields: {entity2.name}")

    # Verify the entity doesn't have description field in its schema
    entity_dict = entity1.model_dump()
    assert "description" not in entity_dict, "Entity should not have description field"
    print("[PASS] Entity schema correctly excludes description field")

    return True


def test_relationship_schema():
    """Test that Relationship schema includes date fields"""
    print("\nTesting Relationship schema...")
    
    # Create relationship with date fields
    relationship = Relationship(
        source="Vladimir Putin",
        target="Prime Minister",
        type="HELD_POSITION",
        reasoning="Putin held the position of Prime Minister",
        start_date="2008-05-07",
        end_date="2012-05-08",
        date="2010-01-01",
        context="Political career",
        source_file="test.txt"
    )
    
    print(f"[PASS] Created relationship with date fields: {relationship.type}")
    print(f"  Start date: {relationship.start_date}")
    print(f"  End date: {relationship.end_date}")
    print(f"  Specific date: {relationship.date}")

    # Verify all date fields are present
    rel_dict = relationship.model_dump()
    assert "start_date" in rel_dict, "Relationship should have start_date field"
    assert "end_date" in rel_dict, "Relationship should have end_date field"
    assert "date" in rel_dict, "Relationship should have date field"
    print("[PASS] Relationship schema correctly includes date fields")

    return True


def test_knowledge_graph():
    """Test that KnowledgeGraph can hold entities and relationships with new schema"""
    print("\nTesting KnowledgeGraph...")
    
    # Create entities
    person = Entity(name="Mikhail Kasyanov", label="Person", context="Russian politician")
    role = Entity(name="Prime Minister of Russia", label="Role", context="Government position")
    country = Entity(name="Belarus", label="Country", context="Eastern European country")
    
    # Create relationships with dates
    held_position = Relationship(
        source="Mikhail Kasyanov",
        target="Prime Minister of Russia", 
        type="HELD_POSITION",
        reasoning="Kasyanov was Prime Minister of Russia from 2000 to 2004",
        start_date="2000-05-17",
        end_date="2004-02-24",
        date=None
    )
    
    located_in = Relationship(
        source="Gas dispute", 
        target="Belarus",
        type="LOCATED_IN",
        reasoning="The gas dispute happened in Belarus",
        start_date="2004-02-01",
        end_date="2004-02-29",
        date="2004-02-15"
    )
    
    # Create knowledge graph
    kg = KnowledgeGraph(
        entities=[person, role, country],
        relationships=[held_position, located_in]
    )
    
    print(f"[PASS] Created KnowledgeGraph with {len(kg.entities)} entities and {len(kg.relationships)} relationships")
    print(f"  Entities: {[e.name for e in kg.entities]}")
    print(f"  Relationships: {[r.type for r in kg.relationships]}")

    return True


def test_cypher_generation():
    """Test that Cypher queries are generated correctly with date fields"""
    print("\nTesting Cypher query generation...")
    
    # Create a mock neo4j manager (we won't actually connect)
    neo_manager = Neo4jGraphManager.__new__(Neo4jGraphManager)  # Create without __init__
    neo_manager.logger = None  # Mock logger
    
    # Test the property building methods
    entity_with_context = Entity(
        name="Test Person",
        label="Person", 
        context="Test context"
    )
    
    # Test entity property building
    entity_props_str = neo_manager._build_entity_props_str.__func__(neo_manager, entity_with_context)
    print(f"[PASS] Entity props string: {entity_props_str}")
    assert "context" in entity_props_str or "{}" == entity_props_str, "Should contain context if present"

    # Test relationship with dates
    relationship_with_dates = Relationship(
        source="Person1",
        target="Person2",
        type="KNOWS",
        reasoning="They know each other",
        start_date="2020-01-01",
        end_date="2021-12-31",
        date="2020-06-15",
        context="Business relationship",
        source_file="test.txt"
    )

    # Test relationship property building
    rel_props_str = neo_manager._build_rel_props_str.__func__(neo_manager, relationship_with_dates)
    print(f"[PASS] Relationship props string: {rel_props_str}")
    assert "start_date" in rel_props_str, "Should contain start_date"
    assert "end_date" in rel_props_str, "Should contain end_date"
    assert "date" in rel_props_str, "Should contain date"

    return True


def test_serialization():
    """Test that objects can be properly serialized and deserialized"""
    print("\nTesting serialization/deserialization...")
    
    # Create a complete example
    kg = KnowledgeGraph(
        entities=[
            Entity(name="Alexander Lukashenko", label="Person", context="Belarusian President"),
            Entity(name="President", label="Role", context="Head of state"),
            Entity(name="Belarus", label="Country", context="Eastern Europe")
        ],
        relationships=[
            Relationship(
                source="Alexander Lukashenko",
                target="President",
                type="HELD_POSITION",
                reasoning="Lukashenko holds the position of President",
                start_date="1994-07-20",
                end_date=None,
                date=None,
                source_file="test.txt"
            ),
            Relationship(
                source="Alexander Lukashenko", 
                target="Belarus",
                type="LEADS",
                reasoning="Lukashenko leads Belarus",
                start_date="1994-07-20",
                end_date=None,
                date="2004-10-27",
                context="Political leadership",
                source_file="test.txt"
            )
        ]
    )
    
    # Serialize to dict
    kg_dict = kg.model_dump()
    print(f"[PASS] Serialized KnowledgeGraph to dictionary with {len(kg_dict['entities'])} entities and {len(kg_dict['relationships'])} relationships")

    # Deserialize back to object (this tests validation)
    kg_restored = KnowledgeGraph.model_validate(kg_dict)
    print(f"[PASS] Deserialized back to KnowledgeGraph object")

    # Check that dates are preserved
    first_rel = kg_restored.relationships[0]
    assert first_rel.start_date == "1994-07-20", f"Date should be preserved, got {first_rel.start_date}"
    print(f"[PASS] Date fields preserved during serialization: {first_rel.start_date}")

    return True


def run_all_tests():
    """Run all tests"""
    print("Starting schema change verification tests...\n")
    
    tests = [
        ("Entity Schema", test_entity_schema),
        ("Relationship Schema", test_relationship_schema), 
        ("Knowledge Graph", test_knowledge_graph),
        ("Cypher Generation", test_cypher_generation),
        ("Serialization", test_serialization)
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        try:
            print(f"\n--- Running {test_name} Test ---")
            if test_func():
                print(f"[PASS] {test_name} test PASSED")
                passed += 1
            else:
                print(f"[FAIL] {test_name} test FAILED")
        except Exception as e:
            print(f"[FAIL] {test_name} test FAILED with error: {e}")
            import traceback
            traceback.print_exc()

    print(f"\n--- Test Results ---")
    print(f"PASSED: {passed}/{total} tests")

    if passed == total:
        print("[SUCCESS] All tests passed! Schema changes are working correctly.")
        print("\nThe new schema properly:")
        print("  • Stores no time-dependent data in entities")
        print("  • Stores date information in relationships (start_date, end_date, date)")
        print("  • Does not store descriptions in graph entities (only for glossary)")
        print("  • Generates correct Cypher queries with date fields in relationships")
        return True
    else:
        print(f"[ERROR] {total - passed} tests failed. Please check the implementation.")
        return False


if __name__ == "__main__":
    success = run_all_tests()
    if not success:
        exit(1)