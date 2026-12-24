# RetailEye

RetailEye is an academic prototype for an AI-assisted retail CCTV monitoring and loss prevention system. This repository contains the Streamlit frontend and a Phase 2 recorded-video backend. It provides a local Streamlit workspace for processing uploaded recordings and reviewing incident workflows.

## Features

- Four sections: Dashboard, Monitor, Incidents, and Settings.
- Local MP4, AVI, and MOV upload with Streamlit's native video player and playback controls.
- Upload file information and replace/remove controls.
- Restricted-zone rectangle configuration with a simple visual preview.
- Clearly labelled sample incident records, filters, details, and session review actions.
- Settings saved locally to `config/settings.json`.
- Light Warm Ivory + Soft Sage visual theme.

The Monitor uses OpenCV and Ultralytics YOLO11n with ByteTrack for CPU-compatible person detection and tracking. Confirmed restricted-zone entry and lingering events are persisted to Supabase with private evidence frames. Dashboard, incident review, and zones use the configured Supabase project. Browser playback format support depends on the browser's media codecs; MP4/H.264 is the most broadly supported option. AVI/MOV uploads are accepted, while playback depends on the codecs in those files.

## Technology

Python 3.12, Streamlit, OpenCV, Ultralytics, Pandas, Pillow, and Supabase. The detector runs locally on CPU; no paid API is used. Google Fonts are requested for Space Grotesk and IBM Plex Mono; system fonts are used if those fonts are unavailable.

## Windows installation and run

1. Install Python 3.12 and open PowerShell in this folder.
2. Create and activate a virtual environment:

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install dependencies and start the app:

   ```powershell
   python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
   python -m pip install -r requirements.txt
   python -m streamlit run app.py
   ```

Streamlit opens the local app in a browser. In Monitor, select a local recording and use the native player controls to play, pause, and seek. Unsupported or damaged media may upload but not decode in the browser; try an MP4 encoded with H.264/AAC in that case.

## Project structure

```text
RetailEye/
├── app.py
├── requirements.txt
├── README.md
├── .streamlit/config.toml
├── pages/                 # Dashboard, monitor, incidents, settings views
├── modules/sample_data.py # Frontend demonstration records
├── config/settings.json   # Local preferences
├── assets/                # Brand assets
└── uploads/               # Local upload workspace
```

## Phase 2 backend

The existing four-page interface is connected to server-side Supabase access. Monitor accepts recorded MP4, AVI, and MOV files, runs YOLO11n person-only inference with persistent ByteTrack IDs, and checks bottom-centre points against saved rectangular zones. ENTRY and STAY timestamps follow source-video time. Event frames are uploaded to the private `evidence` bucket; incident review status is stored in Supabase.

The repository uses the existing `incidents` columns `id`, `created_at`, `video_name`, `event_type`, `zone_id`, `zone_name`, `tracking_id`, `video_timestamp`, `evidence_path`, `review_status`, and `reviewed_at`; and `zones` columns `id`, `created_at`, `video_name`, `zone_name`, `x_min`, `y_min`, `x_max`, and `y_max`. Zones use 0–100 percentages and are associated with a video name. Existing Supabase tables and policies must permit the server-side key to read/write these rows and the private bucket. The application does not create or change schema or policies.

For CPU-only PyTorch, install its Windows CPU wheels first with the command above, then install `requirements.txt`. The first processing run downloads the public `yolo11n.pt` model if it is not already cached.

Run focused tests with `python -m unittest discover -s tests -v`.
