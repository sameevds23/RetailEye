# RetailEye

**AI-Assisted Retail CCTV Monitoring and Loss-Prevention System**

RetailEye is an academic prototype designed to assist retail staff in monitoring recorded CCTV footage. It detects and tracks people, monitors selected restricted areas, and generates alerts when specific events occur.

The system captures evidence images and stores incident information so that staff can review flagged events through a central dashboard.

## Features

### 1. Dashboard
- Displays the total number of incidents.
- Shows Pending, Reviewed and Dismissed incident counts.
- Displays recent incidents with evidence images.
- Provides an ENTRY and STAY incident breakdown.
- Allows users to navigate to incidents using status filters.

### 2. Monitor
- Upload recorded CCTV videos in MP4, AVI and MOV formats.
- Preview uploaded footage.
- Configure rectangular restricted zones.
- Set a lingering-time threshold.
- Detect and track people in the video.
- Generate incidents when configured conditions are met.

### 3. Incident Detection

RetailEye identifies two types of events:

- **ENTRY:** A person enters a configured restricted area.
- **STAY:** A person remains inside a restricted area beyond the configured time threshold.

The system captures an evidence image and records relevant incident details.

### 4. Incident Management
- View incidents in a visual evidence gallery.
- Inspect captured evidence images.
- Filter incidents by event type and review status.
- Mark incidents as Pending, Reviewed or Dismissed.
- Export incident records as CSV.

### 5. Settings
- Manage available application storage preferences.
- Configure local application preferences.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.12 | Main programming language |
| Streamlit | Application interface |
| OpenCV | Video processing |
| YOLO11n | Person detection |
| ByteTrack | Person tracking |
| NumPy | Zone and coordinate calculations |
| Supabase | Backend database and evidence storage |
| PostgreSQL | Incident and zone data storage |
| Pandas | Data handling and CSV export |

The detection pipeline runs locally using CPU-compatible inference. No paid AI API is required.

## System Workflow

1. The user uploads recorded CCTV footage.
2. OpenCV reads and processes the video.
3. YOLO11n detects people in the frames.
4. ByteTrack tracks detected people across frames.
5. The system checks whether tracked people enter or remain inside configured restricted zones.
6. ENTRY and STAY incidents are generated when the configured conditions are satisfied.
7. Evidence images and incident details are saved to Supabase.
8. Staff review the generated incidents through the RetailEye dashboard.

## Windows Installation and Setup

### Prerequisites

- Windows 10 or later.
- Python 3.12.
- Git (optional, for cloning the repository).
- Internet connection for installing dependencies and downloading the detection model.

### Step 1: Download the project

Clone the repository:

```powershell
git clone https://github.com/sameevds23/RetailEye.git
cd RetailEye
```

Alternatively, download the repository as a ZIP file and extract it.

### Step 2: Create a virtual environment

```powershell
py -3.12 -m venv .venv
```

### Step 3: Install dependencies

First install CPU-compatible PyTorch:

```powershell
.\.venv\Scripts\python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
```

Then install the remaining project dependencies:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Step 4: Configure Supabase

RetailEye requires a configured Supabase project.

The project uses:
- Supabase PostgreSQL for incident and restricted-zone records.
- A private Supabase Storage bucket named `evidence` for captured evidence images.

Create a local `.env` file in the project root and configure the Supabase credentials using the variable names expected by the application.

Each teammate must obtain authorised access to the project credentials. Never upload `.env` or secret keys to GitHub.

The required Supabase tables and storage bucket must be configured before running the application.

### Step 5: Start RetailEye

After completing the initial setup, double-click:

```text
START.bat
```

Alternatively, run:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The application will open in your browser at:

`http://localhost:8501`

To stop the application, use `STOP.bat` or stop the running Streamlit process.

## Project Structure

```text
RetailEye/
│
├── app.py
├── requirements.txt
├── README.md
├── START.bat
├── STOP.bat
│
├── .streamlit/
│   └── config.toml
│
├── modules/
│   ├── video_processor.py
│   ├── zone_rules.py
│   └── supabase_repository.py
│
├── pages/
│   ├── dashboard.py
│   ├── monitor.py
│   ├── incidents.py
│   └── settings.py
│
├── assets/
├── config/
├── uploads/
├── evidence/
└── tests/
```

## Database and Storage

RetailEye uses Supabase for persistent data storage.

The `incidents` table stores:
- Incident ID and creation timestamp.
- Video name and event type.
- Restricted-zone information.
- Temporary tracking ID.
- Video timestamp.
- Evidence image path.
- Review status and review timestamp.

The `zones` table stores:
- Zone ID and creation timestamp.
- Associated video name.
- Zone name.
- Rectangular zone coordinates.

Evidence images are stored in a private Supabase Storage bucket.

The application uses the existing database schema and does not automatically create or modify database tables or security policies.

## Testing

Run the project tests using:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The project includes tests for restricted-zone logic, incident status handling and video validation.

## Limitations

- Detection performance depends on video quality, lighting, camera angles and visibility.
- Restricted-zone coordinates must be configured correctly for the selected camera view.
- Tracking IDs are temporary and may change when a person is lost from tracking.
- Browser video playback depends on supported media codecs.
- Generated incidents require human review and do not independently establish theft or wrongdoing.

## Privacy and Responsible Use

- Use only authorised CCTV footage.
- The system is designed for person detection and tracking, not facial recognition.
- Evidence images and incident information are stored for authorised review.
- The application is an academic prototype and is not intended to replace human security personnel.

## Project Repository

GitHub: https://github.com/sameevds23/RetailEye

**RetailEye — Making CCTV monitoring more focused, organised and reviewable.**
