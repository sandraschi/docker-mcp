// Dev default is the dev backend (10807). Installer builds set VITE_API_BASE to the
// operator backend port (see native/tauri.conf.json beforeBuildCommand).
export const API_BASE: string = import.meta.env.VITE_API_BASE ?? "http://127.0.0.1:10807";

const backend = new URL(API_BASE || window.location.origin);
/** Host and port that this page really talks to (they differ between dev and the installed app). */
export const BACKEND_HOST = backend.host;
export const BACKEND_PORT = backend.port || (backend.protocol === "https:" ? "443" : "80");
