import sqlite3
import os
from difflib import SequenceMatcher
import logging


class EntityNameNormalizer:
    """Handles entity name normalization, fuzzy matching, and storage in SQLite."""
    
    def __init__(self, sqlite_db_path: str = "entities.db"):
        self.sqlite_db_path = sqlite_db_path
        self.logger = logging.getLogger("EntityNameNormalizer")
        self.init_sqlite_db()

    def init_sqlite_db(self):
        """Initialize the SQLite database and create the entities table if it doesn't exist."""
        conn = sqlite3.connect(self.sqlite_db_path)
        cursor = conn.cursor()
        
        # Create table to store only normalized entity names for matching
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS entities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Migration: Check if description column exists, add if not
        cursor.execute("PRAGMA table_info(entities)")
        columns = [info[1] for info in cursor.fetchall()]
        if "description" not in columns:
            try:
                cursor.execute("ALTER TABLE entities ADD COLUMN description TEXT")
                self.logger.info("Added 'description' column to entities table.")
            except Exception as e:
                self.logger.error(f"Failed to add description column: {e}")

        conn.commit()
        conn.close()

    def normalize_name(self, name: str) -> str:
        """Convert entity name to lowercase for consistent comparison."""
        return name.lower().strip()

    def get_similar_entity(self, name: str, threshold: float = 0.8) -> str:
        """Use fuzzy matching to find similar entity names in the SQLite database."""
        normalized_name = self.normalize_name(name)
        conn = sqlite3.connect(self.sqlite_db_path)
        cursor = conn.cursor()
        
        # Get all entity names from the database (they are already normalized/lowercase)
        cursor.execute("SELECT name FROM entities")
        stored_entities = cursor.fetchall()
        
        conn.close()
        
        best_match = None
        best_ratio = 0
        
        for (stored_name,) in stored_entities:
            # Calculate similarity ratio between normalized names
            ratio = SequenceMatcher(None, normalized_name, stored_name).ratio()
            if ratio > best_ratio and ratio >= threshold:
                best_ratio = ratio
                best_match = stored_name  # Return the normalized form from the database
        
        return best_match

    def add_entity_to_db(self, name: str, description: str = None):
        """Add a normalized (lowercase) entity name to the SQLite database."""
        normalized_name = self.normalize_name(name)
        conn = sqlite3.connect(self.sqlite_db_path)
        cursor = conn.cursor()
        
        # Check if this name already exists in the database
        cursor.execute("SELECT name FROM entities WHERE name = ?", (normalized_name,))
        existing = cursor.fetchone()
        
        if existing is None:
            # No similar name exists, so add the new normalized name
            try:
                cursor.execute(
                    "INSERT INTO entities (name, description) VALUES (?, ?)",
                    (normalized_name, description)
                )
                conn.commit()
            except sqlite3.IntegrityError:
                # This means the name already exists, which is fine
                pass
            finally:
                conn.close()
        else:
            # A similar name already exists, so don't add a duplicate
            # Optionally update description if missing? For now, we leave it.
            conn.close()

    def get_relevant_context(self, names: list[str], threshold: float = 0.8) -> list[dict]:
        """
        Search for entities in the DB that match the provided names and return their descriptions.
        Returns a list of dicts: [{'name': 'Original Name', 'match': 'Matched Name', 'description': '...'}, ...]
        """
        if not names:
            return []

        conn = sqlite3.connect(self.sqlite_db_path)
        cursor = conn.cursor()
        
        # Fetch all entities with descriptions
        cursor.execute("SELECT name, description FROM entities WHERE description IS NOT NULL")
        stored_entities = cursor.fetchall()  # [(name, desc), ...]
        conn.close()
        
        results = []
        
        # Optimize: If DB is huge, fetching all is bad. But for now it's likely fine or we need FTS.
        # Given "fuzzy matching" requirement, full scan might be needed unless we use a specialized index.
        
        normalized_inputs = {name: self.normalize_name(name) for name in names}
        
        for input_name, norm_input in normalized_inputs.items():
            best_match = None
            best_desc = None
            best_ratio = 0
            
            for stored_name, stored_desc in stored_entities:
                ratio = SequenceMatcher(None, norm_input, stored_name).ratio()
                if ratio > best_ratio and ratio >= threshold:
                    best_ratio = ratio
                    best_match = stored_name
                    best_desc = stored_desc
            
            if best_match:
                results.append({
                    "original_name": input_name,
                    "matched_name": best_match,
                    "description": best_desc
                })
                
        return results

    def normalize_entity_names(self, graph_data) -> object:
        """Normalize entity names (to lowercase) and use fuzzy matching to merge similar entities."""
        # Create a mapping of original names to lowercase names based on fuzzy matching
        name_mapping = {}
        
        # Process all entities in the graph data
        for entity in graph_data.entities:
            # Check if there's a similar name already in the database
            similar_name = self.get_similar_entity(entity.name)
            
            if similar_name:
                # Use the similar name (lowercase from DB) instead of the new one to merge entities
                name_mapping[entity.name] = similar_name
                self.logger.info(f"Merged entity '{entity.name}' with existing entity '{similar_name}'")
            else:
                # Add the new name to the database (in lowercase)
                normalized_name = self.normalize_name(entity.name)
                self.add_entity_to_db(entity.name)
                name_mapping[entity.name] = normalized_name  # Use the lowercase version
        
        # Update entity names based on the mapping
        for entity in graph_data.entities:
            if entity.name in name_mapping:
                entity.name = name_mapping[entity.name]
        
        # Update relationship source and target names based on the mapping
        for rel in graph_data.relationships:
            if rel.source in name_mapping:
                rel.source = name_mapping[rel.source]
            if rel.target in name_mapping:
                rel.target = name_mapping[rel.target]
        
        return graph_data

    def clear_entities_db(self):
        """Clear all entities from the SQLite database."""
        conn = sqlite3.connect(self.sqlite_db_path)
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM entities")
        conn.commit()
        conn.close()
        
        self.logger.info("Cleared all entities from the database")