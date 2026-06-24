import os
import time
import logging
import google.oauth2.credentials
import googleapiclient.discovery
import googleapiclient.errors
from googleapiclient.http import MediaFileUpload

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class YouTubeUploader:
    def __init__(self):
        self.client_id = os.environ.get('YT_CLIENT_ID')
        self.client_secret = os.environ.get('YT_CLIENT_SECRET')
        self.refresh_token = os.environ.get('YT_REFRESH_TOKEN')

        if not all([self.client_id, self.client_secret, self.refresh_token]):
            logger.error("Missing YouTube OAuth2 environment variables (YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN).")
            # In a real production scenario, you might want to raise an error here

        self.youtube = self.get_authenticated_service()

    def get_authenticated_service(self):
        """Builds the authenticated YouTube service headlessly."""
        if not self.refresh_token:
            return None

        credentials = google.oauth2.credentials.Credentials(
            token=None,
            refresh_token=self.refresh_token,
            client_id=self.client_id,
            client_secret=self.client_secret,
            token_uri="https://oauth2.googleapis.com/token"
        )

        return googleapiclient.discovery.build("youtube", "v3", credentials=credentials)

    def upload_video(self, file_path, title, description, category_id="1", tags=None, privacy_status="private"):
        """Uploads a video to YouTube with resumable chunked media streaming and retry logic."""
        if not self.youtube:
            logger.error("YouTube service not initialized. Skipping upload.")
            return None

        body = {
            'snippet': {
                'title': title,
                'description': description,
                'tags': tags or [],
                'categoryId': category_id
            },
            'status': {
                'privacyStatus': privacy_status
            }
        }

        # MediaFileUpload with chunksize=10MB
        media = MediaFileUpload(file_path, chunksize=10485760, resumable=True)

        request = self.youtube.videos().insert(
            part=','.join(body.keys()),
            body=body,
            media_body=media
        )

        response = None
        error = None
        retry_count = 0
        max_retries = 10

        logger.info(f"Starting upload for: {file_path}")

        while response is None:
            try:
                status, response = request.next_chunk()
                if status:
                    logger.info(f"Uploaded {int(status.progress() * 100)}%")
            except googleapiclient.errors.HttpError as e:
                if e.resp.status in [500, 502, 503, 504]:
                    error = f"A transient HTTP error {e.resp.status} occurred."
                else:
                    raise e
            except Exception as e:
                error = f"An unexpected error occurred: {e}"

            if error:
                retry_count += 1
                if retry_count > max_retries:
                    logger.error(f"Max retries reached. Upload failed: {error}")
                    return None

                sleep_time = retry_count * 5
                logger.warning(f"{error} Retrying in {sleep_time} seconds...")
                time.sleep(sleep_time)
                error = None # Reset error for next attempt

        video_id = response.get('id')
        logger.info(f"Upload successful! Video ID: {video_id}")
        return video_id

if __name__ == "__main__":
    # uploader = YouTubeUploader()
    # uploader.upload_video("test.mp4", "Test Video", "This is a test")
    pass
