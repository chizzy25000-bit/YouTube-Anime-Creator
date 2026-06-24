import os
import shutil
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class WorkspaceManager:
    def __init__(self):
        self.base_temp = "./temp"
        self.audio_dir = os.path.join(self.base_temp, "audio")
        self.image_dir = os.path.join(self.base_temp, "images")
        self.scene_dir = os.path.join(self.base_temp, "scenes")
        self.output_dir = "./output"
        self.setup_workspace()

    def setup_workspace(self):
        """Dynamically creates the workspace layout."""
        dirs = [self.audio_dir, self.image_dir, self.scene_dir, self.output_dir]
        for d in dirs:
            if not os.path.exists(d):
                os.makedirs(d)
                logger.info(f"Created directory: {d}")
            else:
                logger.info(f"Directory already exists: {d}")

    def delete_scene_sources(self, scene_id):
        """Wipes a specific scene's raw .png and .mp3 source files."""
        audio_path = os.path.join(self.audio_dir, f"scene_{scene_id}.mp3")
        image_path = os.path.join(self.image_dir, f"scene_{scene_id}.png")

        if os.path.exists(audio_path):
            os.remove(audio_path)
            logger.info(f"Deleted audio source: {audio_path}")
        if os.path.exists(image_path):
            os.remove(image_path)
            logger.info(f"Deleted image source: {image_path}")

    def purge_pipeline(self):
        """Force-deletes the entire ./temp/ directory tree and cleans up ./output/."""
        if os.path.exists(self.base_temp):
            shutil.rmtree(self.base_temp)
            logger.info(f"Purged temp directory: {self.base_temp}")

        if os.path.exists(self.output_dir):
            for filename in os.listdir(self.output_dir):
                file_path = os.path.join(self.output_dir, filename)
                try:
                    if os.path.isfile(file_path) or os.path.islink(file_path):
                        os.unlink(file_path)
                    elif os.path.isdir(file_path):
                        shutil.rmtree(file_path)
                    logger.info(f"Deleted output file/dir: {file_path}")
                except Exception as e:
                    logger.error(f'Failed to delete {file_path}. Reason: {e}')

        # Re-initialize basic structure if needed for next run
        self.setup_workspace()

if __name__ == "__main__":
    wm = WorkspaceManager()
    # wm.purge_pipeline() # Uncomment to test purge
