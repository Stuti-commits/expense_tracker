import { createContext, useContext, useEffect, useState } from "react";
import {
  onAuthStateChanged,
  signInWithEmailAndPassword,
  createUserWithEmailAndPassword,
  signOut,
} from "firebase/auth";
import { auth } from "./firebase.js";
import { api } from "./api.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  // false until Firebase tells us whether someone is already signed in,
  // so a page refresh doesn't flash the login screen.
  const [ready, setReady] = useState(false);
  const [syncError, setSyncError] = useState("");

  useEffect(() => {
    const unsubscribe = onAuthStateChanged(auth, async (firebaseUser) => {
      setSyncError("");
      if (firebaseUser) {
        // Creates the users row in Postgres on first login; harmless after that.
        try {
          await api.syncUser();
        } catch (e) {
          setSyncError(e.message);
        }
      }
      setUser(firebaseUser);
      setReady(true);
    });
    return unsubscribe;
  }, []);

  const value = {
    user,
    ready,
    syncError,
    login: (email, password) => signInWithEmailAndPassword(auth, email, password),
    register: (email, password) => createUserWithEmailAndPassword(auth, email, password),
    logout: () => signOut(auth),
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}
