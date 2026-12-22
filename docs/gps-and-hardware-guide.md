# Budget GPS & Android Phone Capture Guide (Kenya Edition)

Dedicated GPS-enabled dashcams can cost KES 12,000–35,000+ in Kenya. Because **BarabaraWatch-KE** decouples video ingestion from GPS telemetry, you can start for **KES 0** using your existing Android phone and scale up cheaply as the project grows.

---

## Option 1: Starter Setup — Your Existing Android Phone (KES 0)

### Method A: Dedicated Dashcam + GPS Sidecar App (Easiest)
1. Install **Droid Dashcam** or **DailyRoads Voyager** (free on Android) and place your phone on a cheap windshield/dashboard mount (~KES 400–800 in Nairobi).
2. Enable **SRT / Subtitle GPS Logging** in the app settings so every `.mp4` clip saves a matching `.srt` file with live latitude, longitude, and speed.
3. Copy both files to your PC and run:
   ```powershell
   barabara run data/raw_videos/mombasa_rd.mp4 --srt data/raw_videos/mombasa_rd.srt --road "Mombasa Road"
   ```

### Method B: Background GPX Logger + Any Video Camera (Most Flexible)
1. Install open-source **GPSLogger** (from F-Droid / GitHub `mendhak/gpslogger`) or **OsmAnd** on your Android phone.
2. Configure logging interval to **1 second** and format to **GPX** (or **CSV**).
3. Start GPS logging before you start recording video (or match the video start timestamp in Africa/Nairobi EAT).
4. Run BarabaraWatch-KE with `--gpx` or `--csv`:
   ```powershell
   barabara run data/raw_videos/thika_rd.mp4 --gpx data/raw_videos/20261223.gpx --road "Thika Superhighway"
   ```

---

## Option 2: Repurposed Old Android Phone (KES 3,000–5,000)

Instead of risking your daily phone in heat/sunlight on the dashboard:
- Buy any working used Android phone with GPS + 1080p camera (no SIM card needed — GPS works completely offline via satellites!).
- Power it via a simple 12V car USB charger (KES 300–500) and transfer clips over Wi-Fi at home.

---

## Option 3: DIY Laptop / Raspberry Pi + USB GPS Dongle (~KES 1,500–2,500)

For fixed or semi-permanent road monitoring:
- Pair a **u-blox NEO-6M / NEO-8M USB GPS receiver** (~KES 1,200–2,000 from Nairobi electronics suppliers or local robotics shops) with a budget 1080p USB webcam.
- Log standard NMEA/GPX points and feed them directly into `barabarawatch.capture.telemetry`.

---

## Option 4: Phase 1 Offline Testing with YouTube Videos (KES 0)

While tuning lane zones and learning how YOLO, ByteTrack, RAM++, Netron, and InterpretML behave on Kenyan traffic, pass static Nairobi/Kenya road coordinates directly:
```powershell
barabara run data/raw_videos/youtube_nairobi_clip.mp4 \
    --detector yolo \
    --road "Waiyaki Way near Westlands" \
    --lat -1.2647 --lon 36.8019 \
    --pre-seconds 30
```
