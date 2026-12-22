# SecureCard Sentinel
### Credit Card Fraud Detection and Transaction Monitoring System

SecureCard Sentinel is a Python-based credit card fraud detection and transaction monitoring application built using Streamlit. It combines rule-based fraud detection with a Random Forest machine learning model to help identify potentially fraudulent transactions.

## Features

- **Fraud Detection:** Combines rule-based checks and Random Forest predictions.
- **Transaction Monitoring:** Monitors transactions and identifies suspicious activity.
- **Customer Dashboard:** Provides customers with transaction-related information.
- **Analytical Dashboard:** Displays transaction statistics and fraud insights.
- **OTP Authentication:** Supports OTP-based authentication.
- **Email Alerts:** Sends email notifications for relevant fraud alerts.
- **Nominee Management:** Includes nominee-related approval and notification functionality.
- **Travel Mode:** Helps account for customer travel when evaluating location-related transaction activity.
- **Admin Features:** Supports customer and system management.

## Technologies Used

- Python
- Streamlit
- Pandas
- Scikit-learn
- SQLite
- Machine Learning
- Rule-Based Fraud Detection

## Project Structure

```text
Secure-card-sentinel-System/
│
├── app.py
├── auth.py
├── fraud_model.py
├── fraud_rules.py
├── database.py
├── otp_auth.py
├── gmail_alert.py
├── nominee_alert.py
├── travel_mode.py
├── chatbot/
├── models/
├── scripts/
├── data/
├── .streamlit/
├── requirements.txt
└── README.md
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/sharmabhumika0101-png/Secure-card-sentinel-System.git
```

### 2. Open the project folder

```bash
cd Secure-card-sentinel-System
```

### 3. Create a virtual environment

```bash
python -m venv venv
```

### 4. Activate the environment

For Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 5. Install dependencies

```bash
pip install -r requirements.txt
```

### 6. Configure environment variables

Add the required credentials and configuration values to your local environment or Streamlit secrets.

Do not upload passwords, API keys, email credentials, or other sensitive information to GitHub.

### 7. Run the application

```bash
python -m streamlit run app.py                                                                    
```

## Machine Learning Approach

The project uses a combination of:

- **Rule-Based Engine:** Evaluates transaction-related conditions and risk factors.
- **Random Forest:** Uses a machine learning model to help classify transactions.

The combined approach supports transaction risk assessment and fraud monitoring.

## Future Improvements

- Improve model performance through further evaluation.
- Add additional transaction analytics.
- Enhance real-time monitoring.
- Improve dashboard visualizations.
- Explore deployment on a cloud platform.

## Author

**Bhumika Sharma**

B.Tech – Data Science  
Usha Mittal Institute of Technology, SNDT Women's University

GitHub: [sharmabhumika0101-png](https://github.com/sharmabhumika0101-png)

## Repository

[SecureCard Sentinel – GitHub](https://github.com/sharmabhumika0101-png/Secure-card-sentinel-System)
