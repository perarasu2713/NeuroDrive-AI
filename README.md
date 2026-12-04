# 🚗 NEO | NextGen Drive Monitor

### AI-Powered Driver Drowsiness Detection & Intelligent Safety Monitoring Platform

\<p align="center">
&#x20; \<img src="[https://img.shields.io/badge/Python-3.10-3776AB?style=for-the-badge&logo=python&logoColor=white](https://img.shields.io/badge/Python-3.10-3776AB?style=for-the-badge\&logo=python\&logoColor=white)" alt="Python"/>
&#x20; \<img src="[https://img.shields.io/badge/Flask-Backend-black?style=for-the-badge&logo=flask](https://img.shields.io/badge/Flask-Backend-black?style=for-the-badge\&logo=flask)" alt="Flask"/>
&#x20; \<img src="[https://img.shields.io/badge/OpenCV-Computer%20Vision-5C3EE8?style=for-the-badge&logo=opencv](https://img.shields.io/badge/OpenCV-Computer%20Vision-5C3EE8?style=for-the-badge\&logo=opencv)" alt="OpenCV"/>
&#x20; \<img src="[https://img.shields.io/badge/MediaPipe-Face%20Mesh-0097A7?style=for-the-badge](https://img.shields.io/badge/MediaPipe-Face%20Mesh-0097A7?style=for-the-badge)" alt="MediaPipe"/>
&#x20; \<img src="[https://img.shields.io/badge/JavaScript-Frontend-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black](https://img.shields.io/badge/JavaScript-Frontend-F7DF1E?style=for-the-badge\&logo=javascript\&logoColor=black)" alt="JavaScript"/>
&#x20; \<img src="[https://img.shields.io/badge/PostgreSQL-Database-4169E1?style=for-the-badge&logo=postgresql&logoColor=white](https://img.shields.io/badge/PostgreSQL-Database-4169E1?style=for-the-badge\&logo=postgresql\&logoColor=white)" alt="PostgreSQL"/>
&#x20; \<img src="[https://img.shields.io/badge/Docker-Deployment-2496ED?style=for-the-badge&logo=docker&logoColor=white](https://img.shields.io/badge/Docker-Deployment-2496ED?style=for-the-badge\&logo=docker\&logoColor=white)" alt="Docker"/>
&#x20; \<img src="[https://img.shields.io/badge/Google%20Cloud-Cloud%20Run-4285F4?style=for-the-badge&logo=googlecloud&logoColor=white](https://img.shields.io/badge/Google%20Cloud-Cloud%20Run-4285F4?style=for-the-badge\&logo=googlecloud\&logoColor=white)" alt="Google Cloud"/>
\</p>

\<p align="center">
&#x20; \<strong>Detect Fatigue. Deliver Intelligent Alerts. Make Every Journey Safer.\</strong>
\</p>

\<p align="center">
&#x20; \<a href="[https://neurodrive-ai-715536387364.asia-south1.run.app/login](https://neurodrive-ai-715536387364.asia-south1.run.app/login)">
&#x20;   \<img src="[https://img.shields.io/badge/🚀\_LIVE_DEMO-Visit_NEO-00CFE8?style=for-the-badge](https://img.shields.io/badge/🚀_LIVE_DEMO-Visit_NEO-00CFE8?style=for-the-badge)" alt="Live Demo"/>
&#x20; \</a>
&#x20; \<a href="[https://github.com/perarasu2713/NeuroDrive-AI](https://github.com/perarasu2713/NeuroDrive-AI)">
&#x20;   \<img src="[https://img.shields.io/badge/GitHub-Source_Code-181717?style=for-the-badge&logo=github](https://img.shields.io/badge/GitHub-Source_Code-181717?style=for-the-badge\&logo=github)" alt="GitHub Repository"/>
&#x20; \</a>
\</p>

---

## 🌐 Live Application

**Experience NEO | NextGen Drive Monitor**

🔗 **Live Demo:** [Open NEO Application](https://neurodrive-ai-715536387364.asia-south1.run.app/login)

- **Hosting:** Google Cloud Run
- **Database:** PostgreSQL
- **Deployment:** Docker-based cloud deployment
- **Connection:** HTTPS

Camera monitoring requires browser camera permission. GPS features require browser location permission.

---

## 📌 1. Project Overview

**NEO | NextGen Drive Monitor** is an AI-powered driver monitoring and safety platform designed to identify signs of driver fatigue and drowsiness through real-time facial analysis.

The application uses computer vision and facial landmark detection to analyze a driver's eye and mouth movements. By calculating the **Eye Aspect Ratio (EAR)** and **Mouth Aspect Ratio (MAR)**, it identifies potential signs of fatigue, prolonged eye closure, and yawning.

When configured detection conditions are satisfied, the system generates alerts and records relevant monitoring events.

The platform combines an intelligent detection engine with a personalized web dashboard, user authentication, monitoring history, GPS-based location information, and emergency notification capabilities.

The primary objective is to demonstrate how artificial intelligence and computer vision can contribute to safer driving experiences.

## 🎯 2. Project Objectives

- Develop a real-time AI-powered driver drowsiness detection system.
- Identify prolonged eye closure and yawning behavior.
- Analyze facial landmarks using MediaPipe Face Mesh.
- Calculate EAR and MAR for fatigue-related analysis.
- Generate visual and browser-based voice alerts.
- Provide a personalized driver monitoring dashboard.
- Maintain monitoring sessions and historical alert records.
- Support emergency contact notifications.
- Provide GPS-based location information when available.
- Deploy the application through a cloud-hosted environment.

---

## ✨ 3. Key Features

### 🚘 Real-Time AI Driver Monitoring

- Live browser camera integration.
- Facial landmark detection using MediaPipe Face Mesh.
- Eye Aspect Ratio calculation.
- Mouth Aspect Ratio analysis.
- Blink detection and counting.
- Yawn detection and counting.
- Continuous eye-closure monitoring.

### 🚨 Intelligent Drowsiness Alert System

- Automatic drowsiness alert generation.
- Visual warnings on the monitoring interface.
- Personalized browser voice alerts.
- Driver-specific alert messages.
- Alert activation and deactivation.
- Sound control functionality.

### 👤 User Authentication

- New user registration.
- Mobile-number-based login.
- Password validation.
- Authenticated dashboard access.
- Personalized user information.

### 📊 Interactive Monitoring Dashboard

- Live camera feed.
- Driver awake/drowsy status.
- Real-time blink count.
- Real-time yawn count.
- Monitoring status indicators.
- Fatigue risk information.

### 📈 Real-Time Analytics

- EAR measurement visualization.
- Drowsiness threshold reference.
- Monitoring session statistics.
- Fatigue-related indicators.
- Historical session reports.

### 📍 GPS Location Services

- Browser-based location capture.
- Latitude and longitude information.
- Location accuracy display.
- Google Maps location access.
- Location information associated with emergency events when available.

### 🛡️ Emergency Contact Management

- Add and manage trusted contacts.
- Telegram integration.
- Gmail notification integration.
- Emergency event history.
- Notification delivery status tracking.

### 📋 Monitoring History & Reports

- Monitoring session records.
- Session duration.
- Total blinks and yawns.
- Drowsiness alert statistics.
- Emergency alert history.
- CSV export functionality.

---

## 🧠 4. AI Detection Methodology

The detection engine uses computer vision and mathematical analysis to evaluate facial landmarks and identify potential fatigue indicators.

### Eye Aspect Ratio (EAR)

EAR estimates the degree of eye openness using six eye landmarks.

[
EAR = \frac{|p_2-p_6|+|p_3-p_5|}{2|p_1-p_4|}
]

Where:

- (p_1,p_4): Horizontal eye landmarks.
- (p_2,p_3,p_5,p_6): Vertical eye landmarks.

A lower EAR value indicates reduced eye openness. Continuous eye closure beyond the configured detection duration can trigger a drowsiness alert.

### Mouth Aspect Ratio (MAR)

MAR helps identify mouth-opening behavior associated with yawning.

[
MAR = \frac{|p_2-p_8|+|p_3-p_7|+|p_4-p_6|}{3|p_1-p_5|}
]

A higher MAR value can indicate a possible yawn.

### Detection Workflow

1. Capture frames from the browser camera.
2. Process frames using OpenCV.
3. Detect facial landmarks using MediaPipe.
4. Extract eye and mouth landmark coordinates.
5. Calculate EAR and MAR.
6. Evaluate eye closure and yawning conditions.
7. Determine whether the configured drowsiness condition is satisfied.
8. Generate appropriate alerts.
9. Record monitoring events and statistics.

### Detection Pipeline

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
          +------+------+
          |             |
          v             v
      Eye Analysis  Mouth Analysis
          |             |
          v             v
      EAR Calculation  MAR Calculation
          |             |
          +------+------+
                 |
                 v
        Drowsiness Detection
                 |
                 v
          Alert Generation
                 |
       +---------+---------+
       |         |         |
       v         v         v
     Visual    Browser   Database
     Warning    Voice    Recording
                Alert       |
                            v
                    Emergency Contacts
```

---

## 🏗️ 5. System Architecture

The application follows a browser-to-server architecture.

| Layer            | Technology               | Responsibility                  |
| ---------------- | ------------------------ | ------------------------------- |
| Frontend         | HTML, CSS, JavaScript    | Dashboard and user interaction  |
| Camera           | Browser MediaDevices API | Camera access and frame capture |
| Backend          | Python, Flask            | Application logic and REST APIs |
| Computer Vision  | OpenCV                   | Image processing                |
| Facial Analysis  | MediaPipe                | Facial landmark detection       |
| Detection Engine | Python                   | EAR, MAR and fatigue analysis   |
| Database         | PostgreSQL               | User and monitoring records     |
| Visualization    | Chart.js                 | Monitoring graphs               |
| Voice Alerts     | Browser Speech Synthesis | Audio warnings                  |
| Notifications    | Telegram API, Gmail      | Emergency notifications         |
| Deployment       | Docker, Google Cloud Run | Cloud hosting                   |

---

## 🛠️ 6. Technology Stack

| Category                  | Technologies                 |
| ------------------------- | ---------------------------- |
| Programming Languages     | Python, JavaScript           |
| Backend Framework         | Flask                        |
| Computer Vision           | OpenCV                       |
| Facial Landmark Detection | MediaPipe Face Mesh          |
| Numerical Processing      | NumPy, SciPy                 |
| Frontend                  | HTML5, CSS3, JavaScript      |
| Data Visualization        | Chart.js                     |
| Database                  | PostgreSQL                   |
| Authentication            | Flask Sessions               |
| Voice Alerts              | Browser Speech Synthesis     |
| Notifications             | Telegram Bot API, Gmail SMTP |
| Containerization          | Docker                       |
| Cloud Hosting             | Google Cloud Run             |
| Version Control           | Git, GitHub                  |
| Development Environment   | Visual Studio Code           |

---

## 📂 7. Project Structure

```text
NeuroDrive-AI/
│
├── static/
│   ├── css/
│   │   └── style.css
│   │
│   └── js/
│       └── script.js
│
├── templates/
│   ├── index.html
│   ├── login.html
│   └── register.html
│
├── screenshots/
│   ├── login.png
│   ├── dashboard.png
│   ├── camera-monitoring.png
│   ├── drowsiness-alert.png
│   ├── ear-graph.png
│   ├── alert-history.png
│   ├── fatigue-analysis.png
│   ├── gps-tracking.png
│   ├── emergency-contacts.png
│   └── session-reports.png
│
├── app.py
├── run_personalized.py
├── drowsiness_detector.py
├── database.py
├── notification_service.py
├── email_service.py
├── voice_alert.py
│
├── requirements.txt
├── Dockerfile
├── .env.example
├── .gitignore
└── README.md
```

*This is a logical overview of the main application components. Additional files may be present in the repository.*

---

## 🚀 8. Installation & Local Setup

Follow these steps to run the project locally.

### Prerequisites

- Python version compatible with the project's dependencies.
- Git.
- Visual Studio Code (recommended).
- Working webcam.
- PostgreSQL database.
- Internet connection for external integrations.

### Step 1: Clone the Repository

```bash
git clone https://github.com/perarasu2713/NeuroDrive-AI.git
```

### Step 2: Navigate to the Project

```bash
cd NeuroDrive-AI
```

### Step 3: Create a Virtual Environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

### Step 4: Install Dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Step 5: Configure Environment Variables

Create a `.env` file in the project root and configure the environment variables required by your application.

Example configuration template:

```env
FLASK_SECRET_KEY=your_secure_random_secret

DATABASE_URL=your_postgresql_connection_string

BROWSER_VOICE_ALERTS=true

TELEGRAM_BOT_TOKEN=your_telegram_bot_token
TELEGRAM_BOT_USERNAME=your_telegram_bot_username

GMAIL_ADDRESS=your_email_address
GMAIL_APP_PASSWORD=your_email_app_password
```

**Security guidelines:**

- Never upload `.env` to GitHub.
- Never expose database passwords or API tokens.
- Use strong application secrets.
- Configure production credentials through secure environment variables or Google Secret Manager.
- Only enable notification integrations after configuring their credentials.

### Step 6: Start the Application

Use the application's configured entry point. The following command is the entry point documented for this project:

```bash
python run_personalized.py
```

### Step 7: Open the Application

```text
http://127.0.0.1:5000
```

Register an account, log in, grant camera permission, and start monitoring.

---

## ☁️ 9. Cloud Deployment

The application is deployed using **Google Cloud Run** with Docker-based containerization.

### Deployment Components

| Component             | Purpose                      |
| --------------------- | ---------------------------- |
| GitHub                | Source code management       |
| Docker                | Application containerization |
| Google Cloud Run      | Cloud application hosting    |
| PostgreSQL            | Persistent application data  |
| Environment Variables | Application configuration    |
| Browser Camera API    | Driver video capture         |

### Deployment Architecture

```text
          GitHub Repository
                 |
                 v
            Docker Build
                 |
                 v
              Container
                 |
                 v
          Google Cloud Run
                 |
          +------+------+
          |             |
          v             v
     Flask Backend  Web Dashboard
          |
          v
      PostgreSQL
          |
          v
    Monitoring Data
          |
          v
  Emergency Notifications
```

### Live Deployment

🔗 **Application:** [NEO | NextGen Drive Monitor](https://neurodrive-ai-715536387364.asia-south1.run.app/login)

The application is hosted on Google Cloud Run.

---

## 📸 10. Application Screenshots

Explore the application interface and its major capabilities.

### 🔐 1. Login Page

![Login Screenshot](screenshots/login.png)

### 🖥️ 2. Main Dashboard

![Dashboard Screenshot](screenshots/dashboard.png)

### 🚘 3. Real-Time Driver Monitoring

![Monitoring Screenshot](screenshots/camera-monitoring.png)

### 🚨 4. Drowsiness Detection Alert

![Drowsiness Alert Screenshot](screenshots/drowsiness-alert.png)

### 📈 5. Eye Aspect Ratio Analytics

![EAR Graph Screenshot](screenshots/ear-graph.png)


### 📋 6. Safety History & Alert Reports

![Alert History Screenshot](screenshots/alert-history.png)

### 📊 7. Fatigue Risk Analysis

![Fatigue Analysis Screenshot](screenshots/fatigue-analysis.png)

### 📍 8. GPS-Based Driver Location

![GPS Tracking Screenshot](screenshots/gps-tracking.png)

### 🛡️ 9. Emergency Contact Management

![Emergency Contacts Screenshot](screenshots/emergency-contacts.png)

### 📑 10. Monitoring Session Reports

![Session Reports Screenshot](screenshots/session-reports.png)

---

## ⚙️ 11. Configuration & Customization

The detection engine uses configurable thresholds and monitoring conditions.

| Parameter           | Description                                 |
| ------------------- | ------------------------------------------- |
| EAR Threshold       | Determines reduced eye openness             |
| MAR Threshold       | Helps identify possible yawning             |
| Drowsiness Duration | Minimum continuous eye-closure duration     |
| Frame Threshold     | Controls frame-based detection              |
| Camera Resolution   | Controls input image dimensions             |
| Frame Interval      | Controls browser frame submission frequency |
| Voice Alerts        | Controls browser-based voice notifications  |

Thresholds should be calibrated and validated under different lighting conditions, camera positions, and driving environments.

---

## 🧪 12. Testing & Validation

Important application test scenarios include:

| Test Scenario                | Expected Behavior                                 |
| ---------------------------- | ------------------------------------------------- |
| User registration            | Account creation                                  |
| Valid login                  | Dashboard access                                  |
| Invalid login                | Authentication rejection                          |
| Camera permission denied     | Camera monitoring unavailable                     |
| Eyes open                    | Awake state                                       |
| Continuous eye closure       | Drowsiness alert when configured condition is met |
| Yawning                      | Yawn detection                                    |
| Browser voice alert          | Audio warning                                     |
| GPS permission granted       | Location information captured                     |
| Emergency contact configured | Notification workflow activated                   |
| Monitoring session completed | Session statistics recorded                       |
| History access               | Previous records displayed                        |

---

## 🔐 13. Security & Privacy

- Authentication is required for protected dashboard access.
- User data is stored in PostgreSQL.
- Application secrets should be maintained outside source control.
- Camera access requires browser permission.
- Location access requires browser permission.
- Emergency contact information should be handled responsibly.
- Production deployments should use HTTPS.
- Database credentials must never be exposed in public repositories.

---

## ⚠️ 14. Limitations & Safety Considerations

- Detection performance depends on camera quality and lighting.
- Facial visibility and camera positioning affect landmark accuracy.
- Glasses, reflections, head movement, and partial face obstruction may affect detection.
- Thresholds require calibration.
- Browser camera and location permissions are required for their respective features.
- Emergency notifications depend on external service availability and configuration.
- Network connectivity is required for cloud-hosted monitoring.

**Safety Disclaimer:** NEO | NextGen Drive Monitor is an experimental driver-assistance and fatigue-monitoring project. It is not a certified automotive safety system and must not replace proper rest, responsible driving, or established vehicle safety technologies.

---

## 🔮 15. Future Enhancements

Potential future improvements include:

- Advanced deep learning-based fatigue classification.
- CNN and LSTM-based temporal behavior analysis.
- Improved head-pose and gaze estimation.
- Multi-face detection and tracking.
- Enhanced real-time video communication.
- Dedicated mobile application.
- Advanced driver behavior analytics.
- Intelligent risk scoring and fatigue prediction.
- Improved notification reliability.
- Integration with vehicle safety systems.
- Expanded real-world testing.

---

## 👨‍💻 16. About the Developer

\<p align="center">   \<strong>PERARASU M.\</strong>\<br/>   Information Technology Engineering Student\<br/>   St. Joseph's College of Engineering \</p>

I am interested in building intelligent software solutions using artificial intelligence, computer vision, and modern web technologies.

### Connect With Me

- 💻 **GitHub:** [perarasu2713](https://github.com/perarasu2713)
- 🌐 **Live Project:** [NEO | NextGen Drive Monitor](https://neurodrive-ai-715536387364.asia-south1.run.app/login)

---

## 🤝 17. Contributions

Suggestions, feedback, and contributions are welcome.

1. Fork the repository.
2. Create a new feature branch.
3. Implement your improvements.
4. Commit your changes.
5. Submit a pull request.

---

## ⭐ 18. Support the Project

If you find this project interesting:

- ⭐ Star the repository.
- 🍴 Fork the project.
- 🐛 Report bugs or issues.
- 💡 Suggest new features.
- 🤝 Contribute to future enhancements.

---

## 📄 19. License

No license is currently specified in this README. Add an appropriate `LICENSE` file to the repository before granting others permission to use, modify, or redistribute the project.

---

\<p align="center">
&#x20; \<strong>🚗 ENGINEERED FOR SAFER JOURNEYS.\</strong>\<br/>
&#x20; \<em>Building intelligent systems that help protect lives through technology.\</em>\<br/>\<br/>
&#x20; \<strong>NEO | NextGen Drive Monitor\</strong>\<br/>
&#x20; Built with Python, Artificial Intelligence, Computer Vision and a vision for safer roads.
\</p>
