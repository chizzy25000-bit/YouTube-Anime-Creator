import unittest
import os
import sqlite3
import json
import numpy as np
from workspace_manager import WorkspaceManager
from script_generator import ScriptGenerator, MovieOutline, ChapterOutline
from video_processor import VideoProcessor
from unittest.mock import MagicMock, patch

class TestPipeline(unittest.TestCase):
    def setUp(self):
        self.wm = WorkspaceManager()
        self.db_path = 'anime_vault.db'

    def tearDown(self):
        if os.path.exists(self.db_path):
            os.remove(self.db_path)
        self.wm.purge_pipeline()

    def test_workspace_manager(self):
        self.assertTrue(os.path.exists(self.wm.audio_dir))
        self.assertTrue(os.path.exists(self.wm.image_dir))
        self.assertTrue(os.path.exists(self.wm.scene_dir))
        self.assertTrue(os.path.exists(self.wm.output_dir))

    def test_script_generator_db_init(self):
        sg = ScriptGenerator(api_key="dummy")
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='completed_movies'")
        self.assertIsNotNone(cursor.fetchone())
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='scene_queue'")
        self.assertIsNotNone(cursor.fetchone())
        conn.close()

    @patch('google.generativeai.GenerativeModel.generate_content')
    def test_script_generator_outline(self, mock_generate):
        # Mocking Gemini response
        mock_response = MagicMock()
        chapters = [{"chapter_title": f"C{i}", "chapter_summary": f"S{i}"} for i in range(12)]
        mock_response.text = json.dumps({"title": "Test Movie", "chapters": chapters})
        mock_generate.return_value = mock_response

        sg = ScriptGenerator(api_key="dummy")
        outline = sg.generate_movie_outline()

        self.assertEqual(outline.title, "Test Movie")
        self.assertEqual(len(outline.chapters), 12)

        # Verify DB entry
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT title FROM completed_movies WHERE title='Test Movie'")
        self.assertIsNotNone(cursor.fetchone())
        conn.close()

    @patch('video_processor.KPipeline')
    def test_video_processor_tts_mock(self, mock_kpipeline):
        # Mock Kokoro pipeline to avoid heavy weights download/loading in unit test if possible
        # but I already loaded it in previous step, so it should be fine.
        vp = VideoProcessor()
        # Mocking the generator
        vp.pipeline = MagicMock()
        vp.pipeline.return_value = [ (None, None, np.zeros(24000)) ]

        audio_path = os.path.join(self.wm.audio_dir, "test_audio.mp3")
        vp.generate_kokoro_tts("Hello world", audio_path)
        self.assertTrue(os.path.exists(audio_path))

    @patch('requests.get')
    def test_video_processor_image_mock(self, mock_get):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.content = b"fake image data"
        mock_get.return_value = mock_response

        vp = VideoProcessor()
        image_path = os.path.join(self.wm.image_dir, "test_image.png")
        vp.generate_image("A beautiful landscape", 123, image_path)
        self.assertTrue(os.path.exists(image_path))
        with open(image_path, 'rb') as f:
            self.assertEqual(f.read(), b"fake image data")

if __name__ == '__main__':
    unittest.main()
