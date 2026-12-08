import { initializeApp } from "firebase/app";
import { getAuth } from "firebase/auth";

// These values come from frontend/.env.local (see .env.example).
// A Firebase web apiKey is not a secret: it only identifies your project.
// Real security comes from Firebase Auth and your backend checking the token.
const firebaseConfig = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
  appId: import.meta.env.VITE_FIREBASE_APP_ID,
};

export const app = initializeApp(firebaseConfig);
export const auth = getAuth(app);
