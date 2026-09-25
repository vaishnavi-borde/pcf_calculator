# Frontend Architecture

## Tech Stack
The frontend is built using a modern, performance-oriented technology stack:
- **Framework**: Next.js 14+ (App Router)
- **Language**: TypeScript
- **Styling**: Tailwind CSS
- **Authentication & Database**: Firebase (react-firebase-hooks)
- **Icons**: Lucide React
- **HTTP Client**: Axios

## Folder Structure
- `/src/app`: Contains the Next.js App Router pages (`page.tsx` for chat, `login/page.tsx` for auth).
- `/src/components`: Reusable UI components (e.g., `Sidebar.tsx`).
- `/src/lib`: Utility files, including the `firebase.ts` configuration.

## Key Components

### 1. Authentication & Security
The app uses Firebase Authentication to manage users. The `layout.tsx` wraps the application, but the main chat interface (`page.tsx`) handles guest vs. logged-in states. Guests can use the chat (in-memory), but only authenticated users have their history saved to Firestore.

### 2. The Sidebar (`Sidebar.tsx`)
The sidebar acts as the control center for chat history. It establishes a real-time listener (`onSnapshot`) to Firestore, fetching all conversations belonging to the logged-in user. It sorts them client-side to bypass complex Firestore indexing requirements. 

### 3. The Chat Interface (`page.tsx`)
This is the core of the application. It maintains a state of `messages`.
- **User Messages**: Handled instantly and pushed to the local state.
- **AI Messages**: The frontend sends a payload to the FastAPI backend. The backend responds with a JSON payload that is parsed and rendered.
- **Interactive UI Elements**: If the AI requires a selection (like choosing a Functional Unit or confirming a Process Flow), the frontend parses the `interactiveOptions` from the JSON payload and renders interactive radio buttons or flowcharts directly in the chat bubble.

## Environment Variables
The frontend requires a `.env.local` file containing Firebase project keys (`NEXT_PUBLIC_FIREBASE_API_KEY`, etc.) to connect to the cloud infrastructure.
