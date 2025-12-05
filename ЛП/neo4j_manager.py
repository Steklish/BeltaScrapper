from typing import Any, Dict, Optional
from neo4j import GraphDatabase
import logging
from schemas import *
from entity_normalizer import EntityNameNormalizer

class Neo4jGraphManager:
    def __init__(self, uri: str, auth: tuple, sqlite_db_path: str = "entities.db"):
        self.driver = GraphDatabase.driver(uri, auth=auth)
        self.logger = logging.getLogger("Neo4jManager")
        self.entity_normalizer = EntityNameNormalizer(sqlite_db_path)

    def init_sqlite_db(self):
        """Initialize the SQLite database and create the entities table if it doesn't exist."""
        conn = sqlite3.connect(self.sqlite_db_path)
        cursor = conn.cursor()

        # Create table to store only normalized entity names for matching
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS entities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        conn.commit()
        conn.close()

    def close(self):
        self.driver.close()

    def _sanitize(self, val: Any) -> str:
        if isinstance(val, str):
            safe_str = val.replace("'", "\\'")
            return f"'{safe_str}'"
        elif isinstance(val, bool):
            return "true" if val else "false"
        elif val is None:
            return "null"
        else:
            return str(val)

    def _build_props_str(self, props: Dict[str, Any]) -> str:
        if not props or all(v is None for v in props.values()):
            return "{}"
        entries = []
        for k, v in props.items():
            if v is not None:  # Only include properties that have values
                entries.append(f"`{k}`: {self._sanitize(v)}") # Added backticks to keys for safety
        return "{" + ", ".join(entries) + "}"

    def _build_rel_props_str(self, rel) -> str:
        # Build properties string from the specific relationship fields
        props_dict = {}
        if rel.context is not None:
            props_dict["context"] = rel.context
        if rel.reasoning is not None:
            props_dict["reasoning"] = rel.reasoning
        if rel.source_file is not None:
            props_dict["source_file"] = rel.source_file

        return self._build_props_str(props_dict)

    def _build_entity_props_str(self, entity) -> str:
        # Build properties string from the specific entity fields
        props_dict = {}
        if entity.context is not None:
            props_dict["context"] = entity.context
        if entity.description is not None:
            props_dict["description"] = entity.description

        return self._build_props_str(props_dict)

    def generate_cypher(self, graph_data: 'KnowledgeGraph') -> List[str]:
        queries = []

        # --- STEP 1: Process Nodes ---
        for entity in graph_data.entities:
            safe_name = self._sanitize(entity.name)
            props_str = self._build_entity_props_str(entity)

            # FIX: We moved the label setting INSIDE the ON CREATE/ON MATCH clauses.
            # logic:
            # 1. Find node by name.
            # 2. If it's new (ON CREATE): Set the Label AND the entity properties.
            # 3. If it exists (ON MATCH): Ensure the Label is applied (e.g. if Kasyanov didn't have :Person before, he gets it now).

            query = (
                f"MERGE (n {{name: {safe_name}}}) "
                f"ON CREATE SET n:{entity.label}, n += {props_str} "
                f"ON MATCH SET n:{entity.label}"
            )
            queries.append(query)

        # --- STEP 2: Process Relationships ---
        for rel in graph_data.relationships:
            source_safe = self._sanitize(rel.source)
            target_safe = self._sanitize(rel.target)
            props_str = self._build_rel_props_str(rel)

            props_cypher = f" {props_str}" if props_str != "{}" else ""

            # FIX: Split MATCH into two lines to avoid Cartesian Product warning
            query = (
                f"MATCH (a {{name: {source_safe}}}) "
                f"MATCH (b {{name: {target_safe}}}) "
                f"MERGE (a)-[r:{rel.type}{props_cypher}]->(b)"
            )
            queries.append(query)
            
        return queries

    def execute_graph(self, graph_data: 'KnowledgeGraph'):
        # Process the graph data to normalize entity names and check for similar entities
        processed_graph_data = self.entity_normalizer.normalize_entity_names(graph_data)

        commands = self.generate_cypher(processed_graph_data) # type: ignore

        with self.driver.session() as session:
            for cmd in commands:
                try:
                    session.run(cmd) # type: ignore
                    self.logger.info(f"SUCCESS: {cmd[:50]}...")
                except Exception as e:
                    self.logger.error(f"Failed to run query: {cmd}\nError: {e}")
                    self.logger.error(f"ERROR: {e}")

    def clear_entities_db(self):
        """Clear all entities from the SQLite database using the entity normalizer."""
        self.entity_normalizer.clear_entities_db()

    def create_indexes(self):
        # Important: Run this once to make lookups fast
        query = "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Entity) REQUIRE n.name IS UNIQUE"
        with self.driver.session() as session:
            session.run(query)