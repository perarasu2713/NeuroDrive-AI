# 🚗 NextGen Drive Monitor
### AI-Powered Driver Drowsiness Detection & Intelligent Safety Monitoring Platform

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10-3776AB?style=for-the-badge&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/Flask-Backend-black?style=for-the-badge&logo=flask" />
  <img src="https://img.shields.io/badge/OpenCV-Computer%20Vision-5C3EE8?style=for-the-badge&logo=opencv" />
  <img src="https://img.shields.io/badge/MediaPipe-Face%20Mesh-0097A7?style=for-the-badge" />
  <img src="https://img.shields.io/badge/JavaScript-Frontend-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black" />
  <img src="https://img.shields.io/badge/PostgreSQL-Database-4169E1?style=for-the-badge&logo=postgresql&logoColor=white" />
</p>

<p align="center">
  <strong>Detect Fatigue. Deliver Intelligent Alerts. Make Every Journey Safer.</strong>
</p>

---

## 📌 Project Overview

**NextGen Drive Monitor** is an AI-powered driver monitoring platform designed to identify signs of driver fatigue and drowsiness through real-time facial analysis.

The system uses computer vision and facial landmark detection to continuously analyze a driver's eye and mouth movements. By evaluating Eye Aspect Ratio (EAR), Mouth Aspect Ratio (MAR), and eye-closure patterns, it identifies potential signs of fatigue and triggers appropriate alerts.

The platform combines an intelligent detection engine with a personalized web dashboard, user authentication, monitoring history, and emergency notification capabilities.

It is designed to provide a practical technology-driven approach to improving driver awareness and road safety.

## 🎯 Project Objectives

- Detect driver drowsiness using real-time facial analysis.
- Identify prolonged eye closure and yawning behavior.
- Generate immediate visual and audio alerts.
- Provide personalized monitoring for registered users.
- Maintain driver-specific monitoring sessions and alert records.
- Support emergency contact notifications.
- Make AI-powered driver monitoring accessible through a web application.

---

## ✨ Key Features

### 1. Real-Time AI Driver Monitoring

- Facial landmark detection using MediaPipe Face Mesh.
- Eye Aspect Ratio (EAR) calculation.
- Mouth Aspect Ratio (MAR) analysis.
- Blink and yawn detection.
- Continuous eye-closure monitoring.
- Detection-based drowsiness classification.

### 2. Intelligent Alert System

- Automatic drowsiness alert generation.
- Visual warning displayed on the monitoring interface.
- Personalized browser voice alerts.
- Dynamic alert activation and deactivation.
- Sound control functionality.
- Driver-specific alert messages.

**Example personalized alerts:**

- "Perarasu, wake up! You are feeling drowsy."
- "Nitish, wake up! You are feeling drowsy."

The alert message uses the name associated with the authenticated driver's session.

### 3. Personalized User Authentication

- New user registration.
- Mobile-number-based login.
- Password and confirmation validation.
- Individual user sessions.
- Protected dashboard access.
- Personalized dashboard information.

Every registered candidate accesses the application using their own credentials.

### 4. Live Monitoring Dashboard

- Real-time blink count.
- Real-time yawn count.
- AWAKE / DROWSY status indicator.
- Live camera monitoring.
- Visual drowsiness warnings.
- Personalized monitoring information.

### 5. Monitoring History & Database

- User-specific monitoring sessions.
- Drowsiness event recording.
- Alert history.
- Emergency notification delivery status.
- Driver location information when available.

### 6. Emergency Notification Integration

The platform includes an emergency notification service designed to notify configured emergency contacts when a drowsiness event occurs.

Supported integration components include:

- Telegram Bot API.
- Email notification using Gmail configuration.
- Emergency contact management.
- Driver location information when available.
- Notification delivery tracking.

Actual notification delivery depends on the required credentials, contact configuration, and service availability.

### 7. Data Visualization

- EAR monitoring history.
- Graphical representation of eye activity.
- Detection threshold visualization.
- Monitoring statistics.
- Historical monitoring insights.

### 8. Cloud Deployment

The application has been prepared for cloud deployment using:

- Docker containerization.
- Google Cloud Run.
- PostgreSQL database connectivity.
- Environment-based configuration.
- Browser-based camera access.

---

## 🧠 How the Detection System Works

The detection pipeline follows a sequence of computer vision and mathematical operations.

```text
                  DRIVER
                     |
                     v
             Browser Camera
                     |
                     v
              Image Capture
                     |
                     v
                 OpenCV
                     |
                     v
             MediaPipe Face Mesh
                     |
                     v
             Facial Landmarks
                     |
          +----------+----------+
          |                     |
          v                     v
     Eye Analysis          Mouth Analysis
          |                     |
          v                     v
    EAR Calculation       MAR Calculation
          |                     |
          +----------+----------+
                     |
                     v
           Drowsiness Detection
                     |
                     v
            Alert Generation
                     |
          +----------+----------+
          |          |          |
          v          v          v
       Visual      Voice     Database
       Warning     Alert     Recording
                                |
                                v
                       Emergency Contacts
```

### Eye Aspect Ratio (EAR)

EAR is used to estimate whether the driver's eyes are open or closed.

\[
EAR = \frac{\|p_2-p_6\|+\|p_3-p_5\|}{2\|p_1-p_4\|}
\]

Where:

- \(p_1\) and \(p_4\) represent horizontal eye landmarks.
- \(p_2,p_3,p_5,p_6\) represent vertical eye landmarks.

A lower EAR value indicates reduced eye openness.

Continuous eye closure over a configured duration can trigger a drowsiness alert.

### Mouth Aspect Ratio (MAR)

MAR helps identify mouth-opening behavior associated with yawning.

\[
MAR = \frac{\|p_2-p_8\|+\|p_3-p_7\|+\|p_4-p_6\|}{3\|p_1-p_5\|}
\]

A higher MAR value can indicate a possible yawn.

### Drowsiness Detection Logic

The system evaluates facial landmarks and eye activity over consecutive frames.

The detection pipeline considers:

1. Facial landmark detection.
2. Eye openness estimation.
3. Continuous eye-closure duration.
4. Mouth-opening behavior.
5. Configured detection thresholds.
6. Alert activation and reset conditions.

When the configured drowsiness condition is satisfied, the system triggers the appropriate alert workflow.

---

## 🏗️ System Architecture

The platform follows a browser-to-server architecture.

| Layer | Technology | Responsibility |
|---|---|---|
| User Interface | HTML, CSS, JavaScript | Dashboard and interaction |
| Camera Access | Browser MediaDevices API | Camera capture |
| Backend | Python, Flask | Application logic and APIs |
| Computer Vision | OpenCV | Image processing |
| Facial Analysis | MediaPipe | Facial landmark detection |
| Detection Engine | Python | EAR, MAR and fatigue analysis |
| Database | PostgreSQL | User and monitoring records |
| Visualization | Chart.js | Graphs and monitoring insights |
| Voice Alerts | Browser Speech Synthesis | Personalized audio warnings |
| Notifications | Telegram API, Gmail | Emergency notifications |
| Deployment | Docker, Google Cloud Run | Cloud hosting |

---

## 🛠️ Technology Stack

### Backend & Programming
- Python 3.10
- Flask
- REST API
- Gunicorn

### Artificial Intelligence & Computer Vision
- OpenCV
- MediaPipe
- NumPy
- Facial Landmark Analysis
- EAR and MAR calculations

### Frontend
- HTML5
- CSS3
- JavaScript
- Chart.js

### Database & Storage
- PostgreSQL
- CSV-based local session logging where configured

### Notifications & Audio
- Telegram Bot API
- Gmail integration
- Browser Speech Synthesis
- Pygame for local audio functionality

### Deployment & Development
- Docker
- Google Cloud Run
- Git
- GitHub
- Visual Studio Code

---

## 🔐 User Authentication & Personalization

A key capability of NextGen Drive Monitor is its personalized user experience.

The application supports individual registration and login.

Each registered user has their own:

- User identity.
- Mobile number.
- Authenticated session.
- Monitoring session.
- Driver-specific alert information.
- Monitoring and alert records.

### Example Workflow

```text
User Registration
       |
       v
User Login
       |
       v
Authentication Validation
       |
       v
Personalized Dashboard
       |
       v
Start Camera Monitoring
       |
       v
AI Drowsiness Detection
       |
       v
Personalized Alert
```

The application retrieves the authenticated driver's information from the server-side session to personalize the dashboard and alert messages.

---

## 📂 Project Structure

The following is a logical overview of the major application components. Individual filenames may vary with the deployed version.

```text
NextGen-Drive-Monitor/
│
├── static/
│   ├── css/
│   │   └── style.css
│   │
│   ├── js/
│   │   └── script.js
│   │
│   └── screenshots/
│
├── templates/
│   ├── index.html
│   ├── login.html
│   └── register.html
│
├── app.py
├── run_personalized.py
├── drowsiness_detector.py
├── database.py
├── notification_service.py
├── telegram_link_bot.py
├── voice_alert.py
│
├── requirements.txt
├── Dockerfile
├── .env.example
├── .gitignore
└── README.md
```

---

## 🚀 Getting Started

Follow these steps to run the application locally.

### Prerequisites

Install the following:

- Python 3.10
- Git
- Visual Studio Code (recommended)
- A working webcam
- PostgreSQL database, if using the PostgreSQL configuration

### Step 1: Clone the Repository

```bash
git clone https://github.com/perarasu2713/NextGen-Drive-Monitor.git
```

```bash
cd NextGen-Drive-Monitor
```

### Step 2: Create a Virtual Environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

### Step 3: Install Dependencies

```bash
python -m pip install --upgrade pip
```

```bash
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

Create a `.env` file in the project root.

Use the following as a template. Configure only the integrations enabled in your application.

```env
FLASK_SECRET_KEY=your_secure_random_secret

DATABASE_URL=your_postgresql_connection_string

BROWSER_VOICE_ALERTS=true

TELEGRAM_BOT_TOKEN=your_telegram_bot_token
TELEGRAM_BOT_USERNAME=your_telegram_bot_username

GMAIL_ADDRESS=your_email_address
GMAIL_APP_PASSWORD=your_email_app_password
```

**Important security practices:**

- Never upload `.env` to GitHub.
- Never publish database passwords or API tokens.
- Use strong application secrets.
- Configure production secrets through secure cloud environment settings or Secret Manager.
- Use a separate webhook configuration if deploying Telegram updates through a webhook.

### Step 5: Start the Application

For the standard Flask development entry point:

```bash
python app.py
```

For the personalized monitoring entry point:

```bash
python run_personalized.py
```

Use the entry point configured for your application version.

### Step 6: Open the Application

```text
http://127.0.0.1:5000
```

Register a new account, log in, grant camera permission, and start monitoring.

---

## ☁️ Cloud Deployment

The application has also been prepared for container-based deployment using Google Cloud Run.

### Deployment Architecture

```text
                GitHub Repository
                       |
                       v
                  Cloud Build
                       |
                       v
                 Docker Image
                       |
                       v
                Google Cloud Run
                       |
             +---------+---------+
             |                   |
             v                   v
        Flask Backend       Browser Dashboard
             |
             v
       PostgreSQL Database
             |
             v
      Monitoring & Alerts
```

### Cloud Deployment Components

| Component | Purpose |
|---|---|
| Docker | Packages the application |
| Cloud Build | Builds the container image |
| Cloud Run | Hosts the Flask application |
| PostgreSQL | Stores application data |
| Environment Variables | Stores application configuration |
| Browser Camera API | Captures driver video |

### Production Considerations

- Configure the container to listen on the Cloud Run-provided `PORT`.
- Use Gunicorn as the production WSGI server.
- Configure database connectivity and credentials securely.
- Enable browser camera access through HTTPS.
- Configure the required notification integrations.
- Monitor application logs and resource usage.
- Validate the application after each deployment.

---

## 📸 Application Screenshots

### 🔐 Login Page
![Login Screenshot](screenshots/login.png)

### 🖥️ Main Dashboard
![Dashboard Screenshot](screenshots/dashboard.png)

### 🚘 Real-Time Driver Monitoring
![Monitoring Screenshot](screenshots/camera-monitoring.png)

### 🚨 Drowsiness Detection Alert
![Drowsiness Alert Screenshot](screenshots/drowsiness-alert.png)

### 📈 Eye Aspect Ratio Analytics
![EAR Graph Screenshot](screenshots/ear-graph.png)

### 📋 Safety History & Alert Reports
![Alert History Screenshot](screenshots/alert-history.png)

### 📊 Fatigue Risk Analysis
![Fatigue Analysis Screenshot](screenshots/fatigue-analysis.png)

### 📍 GPS-Based Driver Location
![GPS Tracking Screenshot](screenshots/gps-tracking.png)

### 🛡️ Emergency Contact Management
![Emergency Contacts Screenshot](screenshots/emergency-contacts.png)

### 📑 Monitoring Session Reports
![Session Reports Screenshot](screenshots/session-reports.png)

*Replace these image paths with screenshots committed to the repository.*

---

## ⚙️ Configuration & Customization

The detection engine uses configurable thresholds and monitoring conditions.

Important configuration parameters may include:

| Parameter | Description |
|---|---|
| EAR Threshold | Determines reduced eye openness |
| MAR Threshold | Helps identify possible yawning |
| Drowsiness Duration | Minimum continuous eye-closure duration |
| Frame Threshold | Controls frame-based detection |
| Camera Resolution | Controls input image dimensions |
| Frame Interval | Controls browser frame submission frequency |
| Sound Control | Enables or disables configured audio alerts |

Thresholds should be calibrated and validated under different lighting conditions, camera positions, and driving environments.

---

## 🧪 Testing & Validation

The application should be validated using the following scenarios:

| Test Scenario | Expected Behavior |
|---|---|
| New user registration | Account is created |
| Valid login | Personalized dashboard opens |
| Invalid credentials | Login is rejected |
| Camera permission denied | Monitoring cannot capture camera frames |
| Eyes open | Driver remains in the awake state |
| Continuous eye closure | Drowsiness alert is triggered when the configured condition is met |
| Yawning | Yawn detection is evaluated |
| Personalized alert | Authenticated driver's name is used |
| User logout | Dashboard access is ended |
| Monitoring history | Recorded events are associated with the correct user |

---

## ⚠️ Limitations & Safety Considerations

- Detection performance depends on camera quality and lighting conditions.
- Facial visibility and camera positioning affect landmark accuracy.
- Glasses, reflections, head movement, and partial face obstruction may affect detection.
- Thresholds require calibration for reliable operation.
- Browser camera permission is required.
- Network connectivity is required for cloud-hosted monitoring.
- Emergency notifications depend on external service availability and configuration.

**Safety Disclaimer:** NextGen Drive Monitor is an experimental driver-assistance and fatigue-monitoring project. It is not a certified automotive safety system and must not replace proper rest, responsible driving, or established vehicle safety technologies.

---

## 🔮 Future Enhancements

Planned areas for further development include:

- Advanced deep learning-based fatigue classification.
- CNN and LSTM-based temporal behavior analysis.
- Improved head-pose and gaze estimation.
- Multi-face detection and tracking.
- WebRTC-based real-time video communication.
- Dedicated mobile application.
- Advanced driver behavior analytics.
- Intelligent risk scoring and fatigue prediction.
- Enhanced notification reliability.
- Integration with vehicle safety systems.
- Expanded testing across real-world driving conditions.

---

## 👨‍💻 Author

**Perarasu M.**

Engineering Student | Information Technology

St. Joseph's College of Engineering

### Connect

- **GitHub:** https://github.com/perarasu2713
- **LinkedIn:** Add your LinkedIn profile URL
- **Portfolio:** Add your portfolio URL

---

## ⭐ Support the Project

If you find this project interesting or useful:

- ⭐ Star the repository.
- 🍴 Fork the project.
- 🐛 Report issues.
- 💡 Suggest improvements.
- 🤝 Contribute to future enhancements.

---

## 📄 License

Choose and add an appropriate open-source license before distributing this project. Until a license is added, the repository should not be assumed to grant general permission to reuse or redistribute its code.

---

<p align="center">
  <strong>ENGINEERED FOR SAFER JOURNEYS.</strong>
  <br/>
  <em>Building intelligent systems that help protect lives through technology.</em>
</p>

<p align="center">
  🚗 Built with Python, AI, Computer Vision and a vision for safer roads.
</p>
