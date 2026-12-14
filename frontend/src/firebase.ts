// Signing in and out. Firebase checks every account and stores the passwords, not this app.
// This is the only file that talks to Firebase.

import { FirebaseError, initializeApp } from "firebase/app";
import {
  createUserWithEmailAndPassword,
  getAuth,
  GithubAuthProvider,
  GoogleAuthProvider,
  onAuthStateChanged,
  sendPasswordResetEmail,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut as firebaseSignOut,
  type User,
} from "firebase/auth";

// From the Firebase console. These identify the project; they are not secret passwords.
const apiKey = import.meta.env.VITE_FIREBASE_API_KEY as string | undefined;
const projectId = import.meta.env.VITE_FIREBASE_PROJECT_ID as string | undefined;

const auth =
  apiKey && projectId
    ? getAuth(initializeApp({ apiKey, projectId, authDomain: `${projectId}.firebaseapp.com` }))
    : null; // not set up yet: the sign-in page explains what to do

export const isSignInSetUp = auth !== null;

// To offer another method, turn it on in the Firebase console and add it here.
const providers = {
  Google: new GoogleAuthProvider(),
  GitHub: new GithubAuthProvider(),
};
// Let people with several Google accounts choose one, instead of reusing the last.
providers.Google.setCustomParameters({ prompt: "select_account" });

export type SignInMethod = keyof typeof providers;

/** Call `onChange` now and whenever someone signs in or out. Returns a function to stop. */
export function watchUser(onChange: (user: User | null) => void): () => void {
  if (auth) return onAuthStateChanged(auth, onChange);
  onChange(null);
  return () => {};
}

export async function signIn(method: SignInMethod): Promise<void> {
  if (auth) await signInWithPopup(auth, providers[method]);
}

export async function signInWithEmail(email: string, password: string): Promise<void> {
  if (auth) await signInWithEmailAndPassword(auth, email, password);
}

export async function createAccount(email: string, password: string): Promise<void> {
  if (auth) await createUserWithEmailAndPassword(auth, email, password);
}

export async function sendPasswordReset(email: string): Promise<void> {
  if (auth) await sendPasswordResetEmail(auth, email);
}

export async function signOut(): Promise<void> {
  if (auth) await firebaseSignOut(auth);
}

/** The header that tells the backend who is asking. Firebase renews the token when needed. */
export async function authHeader(): Promise<Record<string, string>> {
  const token = await auth?.currentUser?.getIdToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/** Explain a failed sign-in, or return null when the user just closed the window. */
export function signInError(error: unknown): string | null {
  switch (error instanceof FirebaseError ? error.code : "") {
    case "auth/popup-closed-by-user":
    case "auth/cancelled-popup-request":
      return null;
    case "auth/popup-blocked":
      return "Your browser blocked the sign-in window. Allow pop-ups for this site and try again.";
    case "auth/account-exists-with-different-credential":
      return "You already have an account with this email. Sign in the way you did before.";
    case "auth/invalid-credential":
    case "auth/user-not-found":
    case "auth/wrong-password":
      return "Wrong email or password.";
    case "auth/email-already-in-use":
      return "This email already has an account. Sign in instead.";
    case "auth/invalid-email":
      return "That email address doesn't look right.";
    case "auth/weak-password":
    case "auth/password-does-not-meet-requirements":
      return "Please choose a longer, stronger password.";
    case "auth/too-many-requests":
      return "Too many attempts. Please wait a few minutes and try again.";
    case "auth/operation-not-allowed":
      return "This sign-in method is not turned on in the Firebase console yet.";
    case "auth/unauthorized-domain":
      return "Add this site's address to Authorized domains in the Firebase console.";
    case "auth/network-request-failed":
      return "Could not reach the sign-in service. Check your internet connection.";
    default:
      console.error(error);
      return "Could not sign you in. Please try again.";
  }
}
