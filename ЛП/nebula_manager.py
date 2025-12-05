from typing import Any, Dict, List
import logging
from schemas import KnowledgeGraph

class NebulaGraphManager:
    def __init__(self, address: str, port: int, user: str, password: str, space: str):
        self.address = address
        self.port = port
        self.user = user
        self.password = password
        self.space = space
        self.logger = logging.getLogger("NebulaManager")
        
        # Lazy import to avoid crashing if lib is missing during dev
        try:
            from nebula3.gclient.net import ConnectionPool
            from nebula3.Config import Config
            self.config = Config()
            self.config.max_connection_pool_size = 10
            self.connection_pool = ConnectionPool()
            self.connection_pool.init([(address, port)], self.config)
        except ImportError:
            self.logger.warning("nebula3 library not found. NebulaGraphManager will not be able to execute queries.")
            self.connection_pool = None

    def close(self):
        if self.connection_pool:
            self.connection_pool.close()

    def _sanitize(self, val: Any) -> str:
        if isinstance(val, str):
            # Nebula uses double quotes usually, or single. 
            # Safest is usually to escape double quotes.
            safe_str = val.replace('"', '\"')
            return f'"{safe_str}"'
        elif isinstance(val, bool):
            return "true" if val else "false"
        elif val is None:
            return "NULL"
        else:
            return str(val)

    def generate_ngql(self, graph_data: KnowledgeGraph) -> List[str]:
        queries = []
        queries.append(f"USE {self.space};")

        # 1. Vertices
        # Group by label to batch inserts if desired, but simple loop is safer for now.
        # Syntax: INSERT VERTEX <tag_name> (prop_name_list) VALUES <vid>: (prop_value_list)
        
        # We assume the Tags and EdgeTypes exist in Nebula with these properties:
        # Tag properties: context (string), description (string), original_name (string - since ID is sanitized)
        # Edge properties: context (string), reasoning (string), source_file (string)
        
        for entity in graph_data.entities:
            # We use the entity name as the VID (Vertex ID). 
            # In Nebula, VIDs can be integers or strings (FIXED_STRING). We assume string VIDs.
            vid = self._sanitize(entity.name)
            
            # Props
            props = {
                "context": entity.context,
                "description": entity.description,
                # "name": entity.name # Redundant if VID is name, but useful if stored as prop
            }
            
            # Filter None
            keys = [k for k, v in props.items() if v is not None]
            values = [self._sanitize(props[k]) for k in keys]
            
            if keys:
                keys_str = ", ".join(keys)
                values_str = ", ".join(values)
                query = f"INSERT VERTEX {entity.label} ({keys_str}) VALUES {vid}: ({values_str});"
            else:
                query = f"INSERT VERTEX {entity.label} () VALUES {vid}: ();"
            
            queries.append(query)

        # 2. Edges
        # Syntax: INSERT EDGE <edge_type> (prop_name_list) VALUES <src_vid> -> <dst_vid>: (prop_value_list)
        for rel in graph_data.relationships:
            src = self._sanitize(rel.source)
            dst = self._sanitize(rel.target)
            
            props = {
                "context": rel.context,
                "reasoning": rel.reasoning,
                "source_file": rel.source_file
            }
            
            keys = [k for k, v in props.items() if v is not None]
            values = [self._sanitize(props[k]) for k in keys]
            
            if keys:
                keys_str = ", ".join(keys)
                values_str = ", ".join(values)
                query = f"INSERT EDGE {rel.type} ({keys_str}) VALUES {src} -> {dst}: ({values_str});"
            else:
                query = f"INSERT EDGE {rel.type} () VALUES {src} -> {dst}: ();"
                
            queries.append(query)

        return queries

    def execute_graph(self, graph_data: KnowledgeGraph):
        if not self.connection_pool:
            self.logger.error("Cannot execute graph: Connection pool not initialized.")
            return

        commands = self.generate_ngql(graph_data)
        
        with self.connection_pool.session_context(self.user, self.password) as session:
            for cmd in commands:
                try:
                    resp = session.execute(cmd)
                    if not resp.is_succeeded():
                        self.logger.error(f"Nebula Query Failed: {cmd}\nError: {resp.error_msg()}")
                    else:
                        self.logger.info(f"Nebula Success: {cmd[:50]}...")
                except Exception as e:
                    self.logger.error(f"Exception executing Nebula query: {e}")
