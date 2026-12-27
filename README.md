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

### Step 5: Configure authentication

RetailEye reads role credentials and its session-signing key from Streamlit Secrets. Do not add real credentials to GitHub. For local development, create `.streamlit/secrets.toml` (this file is ignored by Git) with this structure:

```toml
[supabase]
url = "YOUR_SUPABASE_URL"
secret_key = "YOUR_SERVER_SIDE_SUPABASE_SECRET_KEY"

[auth]
session_signing_key = "PASTE_A_RANDOM_64_CHARACTER_HEX_VALUE_HERE"

[auth.users.viewer]
role = "Viewer"
salt = "PASTE_A_32_CHARACTER_HEX_SALT_HERE"
iterations = 600000
password_hash = "PASTE_THE_GENERATED_PBKDF2_SHA256_HASH_HERE"

[auth.users.developer]
role = "Developer"
salt = "PASTE_A_DIFFERENT_32_CHARACTER_HEX_SALT_HERE"
iterations = 600000
password_hash = "PASTE_THE_GENERATED_PBKDF2_SHA256_HASH_HERE"
```

Generate a signing key with `python -c "import secrets; print(secrets.token_hex(32))"`. Generate each password record separately with `python -c "from getpass import getpass; from modules.auth import make_password_record; print(make_password_record(getpass()))"`. Copy the returned `salt`, `iterations`, and `password_hash` into the matching role section. The password itself is never written to the file.

For Streamlit Community Cloud, add the same TOML sections in the existing app's **Manage app → Settings → Secrets**. The app reads Supabase credentials only in server-side Python code. The Viewer receives read-only page and action access; the Developer receives the full navigation and review controls.

### Step 6: Apply the video-run migration

Run [`supabase/migrations/20261226_video_processing_runs.sql`](supabase/migrations/20261226_video_processing_runs.sql) once in the existing Supabase project's SQL Editor before deploying this version. It creates run metadata and a nullable incident run reference; existing incident rows remain intact and keep a NULL run reference. It adds no public policies. This is required to distinguish repeated uploads with the same filename and to record successful runs that produce zero incidents.

### Step 7: Start RetailEye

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

## Existing deployment update

Keep the current Streamlit Community Cloud app attached to `sameevds23/RetailEye`, its existing branch, and `app.py`. After the new Streamlit Secrets and the SQL migration are configured, push the reviewed changes to the existing branch. Community Cloud watches the connected GitHub repository and redeploys pushed changes. Do not create another app or repository. Open the existing app's **Manage app → Logs** if a deployment or video-processing error remains.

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
│   ├── auth.py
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
├── supabase/migrations/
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

The project includes tests for restricted-zone logic, authentication, incident status handling, video-run records, local video persistence and video validation.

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
