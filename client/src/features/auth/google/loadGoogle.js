const SCRIPT_URL = "https://accounts.google.com/gsi/client";

let pending = null;

/**
 * Loads Google Identity Services once and resolves with `google.accounts.id`.
 * If the script cannot be loaded (blocked, offline) it rejects, and the next call tries again.
 */
export function loadGoogle() {
  const ready = window.google?.accounts?.id;
  if (ready) return Promise.resolve(ready);
  if (pending) return pending;

  pending = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = SCRIPT_URL;
    script.async = true;
    script.defer = true;
    script.onload = () => {
      const id = window.google?.accounts?.id;
      if (id) resolve(id);
      else reject(new Error("Google sign-in did not start"));
    };
    script.onerror = () => {
      script.remove();
      reject(new Error("Google sign-in could not be loaded"));
    };
    document.head.appendChild(script);
  }).finally(() => {
    pending = null;
  });
  return pending;
}