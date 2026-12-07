# Local Setup Guide

This document explains how to get the project running on your local machine.

## Prerequisites
- Node.js (v18+)
- Python (v3.10+)
- A Firebase Account (Free)
- A Google Gemini API Key

## 1. Backend Setup (FastAPI + AI)
1. Open a terminal and navigate to the `backend` folder.
2. Create a virtual environment:
   ```bash
   python -m venv venv
   ```
3. Activate the virtual environment:
   - Windows: `.\venv\Scripts\activate`
   - Mac/Linux: `source venv/bin/activate`
4. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
5. Set your Gemini API key as an environment variable (or hardcode it in testing).
6. Run the server:
   ```bash
   python -m uvicorn main:app --reload --port 8000
   ```
   *The backend will be live at `http://localhost:8000`*

## 2. Frontend Setup (Next.js)
1. Open a new terminal and navigate to the `frontend` folder.
2. Install dependencies:
   ```bash
   npm install
   ```
3. Create a `.env.local` file in the `frontend` folder and add your Firebase credentials:
   ```env
   NEXT_PUBLIC_FIREBASE_API_KEY=your-api-key
   NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN=your-auth-domain
   NEXT_PUBLIC_FIREBASE_PROJECT_ID=your-project-id
   NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET=your-bucket
   NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID=your-sender-id
   NEXT_PUBLIC_FIREBASE_APP_ID=your-app-id
   ```
4. Run the development server:
   ```bash
   npm run dev
   ```
   *The frontend will be live at `http://localhost:3000`*

## 3. Firebase Configuration
Ensure your Firebase project has the following enabled:
- **Authentication**: Email/Password and/or Google Sign-In.
- **Firestore Database**: Running in "Test Mode" (or with configured security rules) so the application can read and write chat histories.
         