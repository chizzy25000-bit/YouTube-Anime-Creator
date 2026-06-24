import os
import sqlite3
import subprocess
import requests
import urllib.parse
import numpy as np
import soundfile as sf
import logging
from kokoro import KPipeline
from workspace_manager import WorkspaceManager

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class VideoProcessor:
    def __init__(self):
        self.wm = WorkspaceManager()
        self.db_path = 'anime_vault.db'
        # Kokoro Pipeline instantiation (Global instance for the class)
        self.pipeline = KPipeline(lang_code='a')

    def generate_kokoro_tts(self, text, output_path):
        """Generates audio using Kokoro TTS."""
        logger.info(f"Generating TTS for: {text[:50]}...")
        generator = self.pipeline(text, voice='af_heart', speed=1, split_pattern=r'\n+')

        audio_arrays = []
        for _, _, audio in generator:
            audio_arrays.append(audio)

        if audio_arrays:
            full_audio = np.concatenate(audio_arrays)
            sf.write(output_path, full_audio, 24000)
            logger.info(f"Saved audio to {output_path}")
            return True
        return False

    def get_audio_duration(self, audio_path):
        """Extracts audio duration using ffprobe."""
        cmd = [
            'ffprobe', '-v', 'error', '-show_entries', 'format=duration',
            '-of', 'default=noprint_wrappers=1:nokey=1', audio_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        return float(result.stdout.strip())

    def generate_image(self, prompt, character_seed, output_path):
        """Generates image using Pollinations.ai API."""
        style_enrichment = "masterpiece, high quality, cinematic anime style, vibrant colors, detailed lines"
        full_prompt = f"{prompt}, {style_enrichment}"
        encoded_prompt = urllib.parse.quote(full_prompt)

        url = f"https://image.pollinations.ai/p/{encoded_prompt}?width=1280&height=720&seed={character_seed}&model=flux&nologo=true"

        logger.info(f"Requesting image: {url[:100]}...")
        response = requests.get(url)
        if response.status_code == 200:
            with open(output_path, 'wb') as f:
                f.write(response.content)
            logger.info(f"Saved image to {output_path}")
            return True
        else:
            logger.error(f"Failed to generate image: {response.status_code}")
            return False

    def compile_scene(self, image_path, audio_path, duration, output_scene_path):
        """Compiles image and audio into a video scene sub-segment."""
        # ffmpeg command with zoompan and audio upsampling
        # d=[duration*24] because input -r is not specified, default is 25 for zoompan usually,
        # but the request asks for -r 24 at the end.
        # For zoompan, 'd' is the number of frames. duration * 24 frames.

        cmd = [
            'ffmpeg', '-y', '-loop', '1', '-i', image_path, '-i', audio_path,
            '-vf', f"scale=2000:-1,zoompan=z='min(zoom+0.0005,1.1)':x='iw/2-(iw/zoom)/2':y='ih/2-(ih/zoom)/2':d={int(duration*24)}:s=1920x1080",
            '-c:v', 'libx264', '-tune', 'stillimage', '-pix_fmt', 'yuv420p', '-r', '24',
            '-c:a', 'aac', '-ar', '44100', '-ac', '2', '-t', str(duration), output_scene_path
        ]

        logger.info(f"Compiling scene: {output_scene_path}")
        subprocess.run(cmd, check=True, capture_output=True)

    def process_next_scene(self):
        """Processes one pending scene from the database."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id, movie_title, scene_number, character_seed, dialogue, image_prompt FROM scene_queue WHERE status = 'pending' ORDER BY id LIMIT 1")
        row = cursor.fetchone()

        if not row:
            conn.close()
            return None

        scene_id, movie_title, scene_num, char_seed, dialogue, image_prompt = row

        audio_path = os.path.join(self.wm.audio_dir, f"scene_{scene_id}.mp3")
        image_path = os.path.join(self.wm.image_dir, f"scene_{scene_id}.png")
        scene_output_path = os.path.join(self.wm.scene_dir, f"scene_{scene_id}.mp4")

        try:
            # 1. TTS
            self.generate_kokoro_tts(dialogue, audio_path)

            # 2. Duration
            duration = self.get_audio_duration(audio_path)

            # 3. Image
            self.generate_image(image_prompt, char_seed, image_path)

            # 4. Compile
            self.compile_scene(image_path, audio_path, duration, scene_output_path)

            # 5. Cleanup source files
            self.wm.delete_scene_sources(scene_id)

            # Update Status
            cursor.execute("UPDATE scene_queue SET status = 'rendered' WHERE id = ?", (scene_id,))
            conn.commit()
            logger.info(f"Successfully rendered scene {scene_id}")

        except Exception as e:
            logger.error(f"Error processing scene {scene_id}: {e}")
            # Optionally mark as failed or leave as pending for retry
            raise e
        finally:
            conn.close()

        return scene_id

    def concatenate_scenes(self, movie_title):
        """Concatenates all rendered scenes into the final movie."""
        concat_file = "concat_list.txt"

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM scene_queue WHERE movie_title = ? AND status = 'rendered' ORDER BY scene_number", (movie_title,))
        rows = cursor.fetchall()
        conn.close()

        if not rows:
            logger.warning("No rendered scenes found to concatenate.")
            return None

        with open(concat_file, 'w') as f:
            for row in rows:
                scene_id = row[0]
                abs_path = os.path.abspath(os.path.join(self.wm.scene_dir, f"scene_{scene_id}.mp4"))
                f.write(f"file '{abs_path}'\n")

        output_movie_path = os.path.join(self.wm.output_dir, f"{movie_title.replace(' ', '_')}.mp4")

        cmd = [
            'ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', concat_file,
            '-c', 'copy', output_movie_path
        ]

        logger.info(f"Merging scenes into: {output_movie_path}")
        subprocess.run(cmd, check=True, capture_output=True)

        # Cleanup
        os.remove(concat_file)
        for row in rows:
            scene_id = row[0]
            scene_path = os.path.join(self.wm.scene_dir, f"scene_{scene_id}.mp4")
            if os.path.exists(scene_path):
                os.remove(scene_path)

        logger.info(f"Final movie compiled: {output_movie_path}")
        return output_movie_path

if __name__ == "__main__":
    # vp = VideoProcessor()
    # vp.process_next_scene()
    pass
