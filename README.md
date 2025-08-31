# YouTube 4K Upscaler (Windows)

This app downloads a YouTube video and re-encodes it to 4K with audio enhancement for offline playback.

Key features:
- Choose a custom output folder (persisted between runs)
- Hi‑Fi audio enhancement: loudness normalization + light compression + 48 kHz resampling
- Select audio bitrate (192/256/320 kbps AAC)
- Interactive progress: download/encoding progress bars and a live download speed chart

## How to run

1. Open the `YouTube4KUpscaler` folder inside your Downloads.
2. Double-click `start_app.bat`.
   - On first run, this creates a local Python virtual environment and installs required packages.
   - During the first encode, the FFmpeg binary will be downloaded automatically.
3. Paste a YouTube link, optionally choose your output folder, and click "Download & Upscale to 4K".
4. The output `.mp4` will be saved to your chosen folder. Click "Open Folder" in the app to navigate there.

## Notes
- Upscaling to 4K re-encodes the video using `libx264` with preset `slow` and `CRF 19`. Audio can be normalized with `loudnorm`, lightly compressed, and resampled to 48 kHz.
- Make sure you have rights to download the content; follow YouTube's Terms of Service and applicable laws.
- If you don't have Python installed, get the latest 64-bit version from https://www.python.org/downloads/windows/ (ensure that "Add Python to PATH" is selected or use the `py` launcher).

