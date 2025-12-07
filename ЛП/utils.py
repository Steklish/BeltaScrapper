import os
from pathlib import Path
from typing import Callable, Any

def apply_to_all_files(folder_path: str, func: Callable[[str], Any]) -> None:
    """
    Recursively apply a function to every file in a directory.
    
    Args:
        folder_path (str): Path to the root folder.
        func (Callable[[str], Any]): Function to apply. It will be called as func(file_path).
    """
    root = Path(folder_path)
    if not root.exists():
        raise FileNotFoundError(f"Folder not found: {folder_path}")
    
    for file_path in root.rglob("*"):
        if file_path.is_file():
            func(str(file_path))