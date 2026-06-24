import sqlite3
import json
import os
import logging
from typing import List
from pydantic import BaseModel, Field
import google.generativeai as genai
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Pydantic Schemas
class ChapterOutline(BaseModel):
    chapter_title: str
    chapter_summary: str

class MovieOutline(BaseModel):
    title: str
    chapters: List[ChapterOutline] = Field(..., min_items=12, max_items=12)

class SceneExpansion(BaseModel):
    scene_number: int
    character_seed: int
    dialogue: str
    image_prompt: str

class ChapterExpansion(BaseModel):
    scenes: List[SceneExpansion] = Field(..., min_items=90, max_items=90)

class ScriptGenerator:
    def __init__(self, api_key: str):
        self.db_path = 'anime_vault.db'
        self.init_db()
        genai.configure(api_key=api_key)
        # Using gemini-1.5-flash as gemini-2.5-flash is not a standard model name yet
        self.model = genai.GenerativeModel('gemini-1.5-flash')

    def init_db(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS completed_movies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT UNIQUE,
                timestamp DATETIME
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS scene_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                movie_title TEXT,
                chapter_title TEXT,
                scene_number INTEGER,
                character_seed INTEGER,
                dialogue TEXT,
                image_prompt TEXT,
                status TEXT DEFAULT 'pending'
            )
        ''')
        conn.commit()
        conn.close()

    def get_banned_titles(self) -> str:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT title FROM completed_movies')
        titles = [row[0] for row in cursor.fetchall()]
        conn.close()
        return ", ".join(titles)

    def generate_movie_outline(self) -> MovieOutline:
        banned_titles = self.get_banned_titles()
        prompt = f"""
        Generate a 12-chapter anime movie macro outline.
        Banned past titles: {banned_titles}.
        Return the result as a structured JSON following this schema:
        {{
          "title": "Unique Movie Title",
          "chapters": [
            {{"chapter_title": "Title 1", "chapter_summary": "Summary 1"}},
            ...
          ]
        }}
        Ensure exactly 12 chapters.
        """

        response = self.model.generate_content(
            prompt,
            generation_config=genai.GenerationConfig(
                response_mime_type="application/json",
                response_schema=MovieOutline
            )
        )
        outline = MovieOutline.model_validate_json(response.text)

        # Store title immediately
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        try:
            cursor.execute('INSERT INTO completed_movies (title, timestamp) VALUES (?, ?)', (outline.title, datetime.now()))
            conn.commit()
        except sqlite3.IntegrityError:
            logger.warning(f"Title '{outline.title}' already exists in completed_movies.")
        conn.close()

        return outline

    def expand_chapter(self, movie_title: str, chapter_outline: ChapterOutline, chapter_index: int):
        logger.info(f"Expanding chapter {chapter_index + 1}: {chapter_outline.chapter_title}")
        prompt = f"""
        Expand the following chapter into exactly 90 highly detailed, chronological scene text blocks for an anime movie titled '{movie_title}'.
        Chapter Title: {chapter_outline.chapter_title}
        Chapter Summary: {chapter_outline.chapter_summary}

        For each scene, provide:
        1. scene_number (starting from {chapter_index * 90 + 1})
        2. character_seed (a unique integer for image consistency)
        3. dialogue (the text to be spoken)
        4. image_prompt (a descriptive prompt for image generation)

        Return the result as a structured JSON following the ChapterExpansion schema.
        Ensure exactly 90 scenes.
        """

        response = self.model.generate_content(
            prompt,
            generation_config=genai.GenerationConfig(
                response_mime_type="application/json",
                response_schema=ChapterExpansion
            )
        )
        expansion = ChapterExpansion.model_validate_json(response.text)

        # Hydration: Bulk insert into scene_queue
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        scene_data = [
            (movie_title, chapter_outline.chapter_title, s.scene_number, s.character_seed, s.dialogue, s.image_prompt)
            for s in expansion.scenes
        ]
        cursor.executemany('''
            INSERT INTO scene_queue (movie_title, chapter_title, scene_number, character_seed, dialogue, image_prompt)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', scene_data)
        conn.commit()
        conn.close()
        logger.info(f"Hydrated {len(expansion.scenes)} scenes for chapter {chapter_index + 1}")

    def run_full_generation(self):
        outline = self.generate_movie_outline()
        logger.info(f"Generated Movie Outline: {outline.title}")
        for i, chapter in enumerate(outline.chapters):
            self.expand_chapter(outline.title, chapter, i)
        return outline.title

if __name__ == "__main__":
    # For testing, you'd need an API key
    # api_key = os.environ.get("GEMINI_API_KEY")
    # if api_key:
    #     gen = ScriptGenerator(api_key)
    #     gen.run_full_generation()
    pass
