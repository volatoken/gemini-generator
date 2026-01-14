"""
Prompt Library Manager
Manages preset prompts and import from external files (TXT, Excel).
"""

import random
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field, asdict
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


# Default English prompts for image generation
DEFAULT_PROMPTS = [
    # Landscapes
    "A serene mountain lake at sunset with purple and orange clouds reflecting on crystal clear water",
    "Mystical forest with bioluminescent mushrooms and fireflies creating magical atmosphere",
    "Futuristic cityscape at night with neon lights and flying vehicles",
    "Ancient temple ruins overgrown with vines in a tropical jungle setting",
    "Aurora borealis dancing over a snow-covered Scandinavian village",
    
    # Fantasy
    "Majestic dragon perched on a cliff overlooking a medieval kingdom",
    "Enchanted library with floating books and magical orbs of light",
    "Steampunk airship flying through clouds above Victorian London",
    "Crystal cave with glowing gemstones and underground waterfall",
    "Phoenix rising from flames with golden and crimson feathers",
    
    # Portraits
    "Cyberpunk character with neon tattoos and holographic accessories",
    "Ethereal elven queen with silver hair and crown of stars",
    "Warrior samurai in ornate armor standing in cherry blossom rain",
    "Witch in cozy cottage brewing colorful potions with black cat",
    "Robot artist painting on canvas in futuristic studio",
    
    # Abstract & Artistic
    "Abstract visualization of music as flowing ribbons of color and light",
    "Geometric patterns inspired by sacred geometry with gold accents",
    "Surreal melting clocks in a dreamscape inspired by Salvador Dali",
    "Fractal universe expanding with cosmic colors and nebulae",
    "Art nouveau style illustration of the four seasons merging",
    
    # Nature
    "Macro photography of dewdrops on a spider web at sunrise",
    "Underwater coral reef teeming with colorful tropical fish",
    "Japanese zen garden with raked sand and cherry blossoms",
    "Vast sunflower field under dramatic storm clouds",
    "Ancient redwood forest with sun rays filtering through mist",
]


@dataclass
class Prompt:
    """Represents a prompt entry"""
    id: str
    text: str
    category: str = "general"
    tags: List[str] = field(default_factory=list)
    usage_count: int = 0
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class PromptLibrary:
    """
    Manages prompt library with:
    - Default preset prompts
    - Import from TXT/Excel files
    - Random selection
    - Category organization
    """
    
    def __init__(self, storage_path: str = None):
        self.storage_path = storage_path or str(
            Path.home() / ".gemini-generator" / "prompts.json"
        )
        self._prompts: Dict[str, Prompt] = {}
        self._load_prompts()
    
    def _load_prompts(self):
        """Load prompts from storage file"""
        try:
            if Path(self.storage_path).exists():
                with open(self.storage_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for item in data:
                        prompt = Prompt(**item)
                        self._prompts[prompt.id] = prompt
                logger.info(f"Loaded {len(self._prompts)} prompts from storage")
        except Exception as e:
            logger.warning(f"Could not load prompts: {e}")
        
        # Load defaults if empty
        if not self._prompts:
            self._load_defaults()
    
    def _load_defaults(self):
        """Load default preset prompts"""
        for i, text in enumerate(DEFAULT_PROMPTS):
            # Determine category from index
            if i < 5:
                category = "landscape"
            elif i < 10:
                category = "fantasy"
            elif i < 15:
                category = "portrait"
            elif i < 20:
                category = "abstract"
            else:
                category = "nature"
            
            prompt_id = f"default_{i:03d}"
            self._prompts[prompt_id] = Prompt(
                id=prompt_id,
                text=text,
                category=category,
                tags=["preset", category]
            )
        
        self._save_prompts()
        logger.info(f"Loaded {len(DEFAULT_PROMPTS)} default prompts")
    
    def _save_prompts(self):
        """Save prompts to storage file"""
        try:
            Path(self.storage_path).parent.mkdir(parents=True, exist_ok=True)
            with open(self.storage_path, "w", encoding="utf-8") as f:
                data = [p.to_dict() for p in self._prompts.values()]
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Could not save prompts: {e}")
    
    def _generate_id(self) -> str:
        """Generate unique prompt ID"""
        import hashlib
        import time
        return hashlib.md5(f"{time.time()}".encode()).hexdigest()[:8]
    
    def add_prompt(
        self, 
        text: str, 
        category: str = "custom",
        tags: List[str] = None
    ) -> Prompt:
        """Add a new prompt"""
        prompt = Prompt(
            id=self._generate_id(),
            text=text,
            category=category,
            tags=tags or ["custom"]
        )
        self._prompts[prompt.id] = prompt
        self._save_prompts()
        logger.info(f"Added prompt: {text[:50]}...")
        return prompt
    
    def add_prompts(
        self, 
        texts: List[str], 
        category: str = "imported"
    ) -> List[Prompt]:
        """Add multiple prompts at once"""
        prompts = []
        for text in texts:
            if text.strip():  # Skip empty lines
                prompt = Prompt(
                    id=self._generate_id(),
                    text=text.strip(),
                    category=category,
                    tags=["imported"]
                )
                self._prompts[prompt.id] = prompt
                prompts.append(prompt)
        
        self._save_prompts()
        logger.info(f"Added {len(prompts)} prompts")
        return prompts
    
    def import_from_txt(self, filepath: str, category: str = "imported") -> List[Prompt]:
        """Import prompts from TXT file (one prompt per line)"""
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                lines = f.readlines()
            
            prompts = []
            for line in lines:
                text = line.strip()
                if text and not text.startswith("#"):  # Skip empty/comment lines
                    prompts.append(text)
            
            return self.add_prompts(prompts, category)
        except Exception as e:
            logger.error(f"Failed to import TXT: {e}")
            raise
    
    def import_from_excel(
        self, 
        filepath: str, 
        sheet_name: str = None,
        prompt_column: int = 0,
        category_column: int = None,
        category: str = "excel_import"
    ) -> List[Prompt]:
        """Import prompts from Excel file"""
        try:
            import openpyxl
            
            wb = openpyxl.load_workbook(filepath)
            ws = wb[sheet_name] if sheet_name else wb.active
            
            prompts = []
            for row in ws.iter_rows(min_row=2, values_only=True):  # Skip header
                text = row[prompt_column] if len(row) > prompt_column else None
                if text and str(text).strip():
                    cat = category
                    if category_column is not None and len(row) > category_column:
                        cat = str(row[category_column] or category)
                    
                    prompts.append(Prompt(
                        id=self._generate_id(),
                        text=str(text).strip(),
                        category=cat,
                        tags=["excel_import"]
                    ))
            
            wb.close()
            
            for prompt in prompts:
                self._prompts[prompt.id] = prompt
            
            self._save_prompts()
            logger.info(f"Imported {len(prompts)} prompts from Excel")
            return prompts
            
        except ImportError:
            logger.error("openpyxl not installed for Excel support")
            raise
        except Exception as e:
            logger.error(f"Failed to import Excel: {e}")
            raise
    
    def get_prompt(self, prompt_id: str) -> Optional[Prompt]:
        """Get prompt by ID"""
        return self._prompts.get(prompt_id)
    
    def get_all_prompts(self) -> List[Prompt]:
        """Get all prompts"""
        return list(self._prompts.values())
    
    def get_by_category(self, category: str) -> List[Prompt]:
        """Get prompts by category"""
        return [p for p in self._prompts.values() if p.category == category]
    
    def get_categories(self) -> List[str]:
        """Get all unique categories"""
        return list(set(p.category for p in self._prompts.values()))
    
    def get_random_prompt(self, category: str = None) -> Optional[Prompt]:
        """Get a random prompt, optionally filtered by category"""
        prompts = self.get_by_category(category) if category else list(self._prompts.values())
        if prompts:
            return random.choice(prompts)
        return None
    
    def get_random_prompts(self, count: int, category: str = None) -> List[Prompt]:
        """Get multiple random prompts without duplicates"""
        prompts = self.get_by_category(category) if category else list(self._prompts.values())
        count = min(count, len(prompts))
        return random.sample(prompts, count)
    
    def update_usage(self, prompt_id: str):
        """Increment usage count for a prompt"""
        if prompt_id in self._prompts:
            self._prompts[prompt_id].usage_count += 1
            self._save_prompts()
    
    def delete_prompt(self, prompt_id: str) -> bool:
        """Delete a prompt"""
        if prompt_id in self._prompts:
            del self._prompts[prompt_id]
            self._save_prompts()
            return True
        return False
    
    def clear_category(self, category: str):
        """Delete all prompts in a category"""
        to_delete = [p.id for p in self._prompts.values() if p.category == category]
        for pid in to_delete:
            del self._prompts[pid]
        self._save_prompts()
        logger.info(f"Cleared {len(to_delete)} prompts from category: {category}")
    
    def search_prompts(self, query: str) -> List[Prompt]:
        """Search prompts by text content"""
        query = query.lower()
        return [p for p in self._prompts.values() if query in p.text.lower()]
    
    def export_to_txt(self, filepath: str, category: str = None):
        """Export prompts to TXT file"""
        prompts = self.get_by_category(category) if category else self.get_all_prompts()
        with open(filepath, "w", encoding="utf-8") as f:
            for prompt in prompts:
                f.write(prompt.text + "\n")
        logger.info(f"Exported {len(prompts)} prompts to {filepath}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get library statistics"""
        prompts = list(self._prompts.values())
        categories = self.get_categories()
        
        return {
            "total_prompts": len(prompts),
            "categories": len(categories),
            "category_counts": {cat: len(self.get_by_category(cat)) for cat in categories},
            "total_usage": sum(p.usage_count for p in prompts),
            "most_used": max(prompts, key=lambda p: p.usage_count).text[:50] if prompts else None
        }
