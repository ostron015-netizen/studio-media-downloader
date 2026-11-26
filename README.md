# 🎬 Studio Media Downloader

A clean, modern, and ad-free desktop GUI for **`yt-dlp`** built with Python and CustomTkinter. Download videos in up to 4K, extract lossless WAV or 320kbps MP3 audio, trim exact segments, and manage entire playlists with automatic folder sorting.

![App Preview](screenshot.png)

## ✨ Features

- **Smart Auto-Quality Detection:** Automatically scans the link and selects the highest available resolution (up to 4K 2160p) in a clean dropdown menu.
- **Instant Metadata Preview:** Displays thumbnail, video title, channel name, and duration immediately upon pasting a link.
- **Lossless & Compressed Audio:** One-click extraction to uncompressed **WAV** (ready for DaVinci Resolve / Premiere) or **320kbps MP3**.
- **Interactive Playlist Manager:** Paste a playlist URL to open a dedicated window where you can pick specific videos and auto-sort downloads into folders by **Playlist Name**, **Channel/Creator**, or **Upload Year**.
- **Built-in Clip Trimmer:** Download only the exact timeframe you need (e.g., `00:15` to `00:45`) without downloading the entire file.
- **Optional SponsorBlock Integration:** Automatically cut out sponsored segments during download.
- **Zero External Setup:** Bundles FFmpeg automatically via `imageio-ffmpeg` — no manual PATH configuration required.

## 🚀 Installation & Running from Source

1. **Clone the repository:**
   ```bash
   git clone https://github.com/ostron015-netizen/studio-media-downloader.git
   cd studio-media-downloader
   ```

2. **Install the required packages:**
   ```bash
   pip install customtkinter yt-dlp imageio-ffmpeg pillow requests
   ```

3. **Run the application:**
   ```bash
   python downloader.py
   ```

## 📦 Building a Standalone `.exe` (Windows)

To package the app into a single executable file that runs without Python installed:

```bash
pip install pyinstaller
pyinstaller --noconsole --onefile --icon="icon.ico" --collect-all customtkinter --collect-all imageio_ffmpeg downloader.py
```

The compiled executable will appear in the `dist/` folder.

## 🛠️ Built With

- [yt-dlp](https://github.com/yt-dlp/yt-dlp) – Core media extraction engine
- [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) – Modern dark-mode UI framework
- [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) – Embedded FFmpeg binaries

## ⚠️ Disclaimer

This tool is intended for personal archiving, educational use, and downloading content you have the rights or permission to save. Please respect copyright laws and platform Terms of Service.