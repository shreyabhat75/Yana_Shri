// Keep Vercel, local Wi-Fi testing and the Docker reverse proxy on separate paths.
export function resolveApiBase(configured, hostname) {
  const url = configured?.trim().replace(/\/+$/, "");
  const loopback = /^(?:localhost|127\.0\.0\.1|\[::1\])$/;
  const localUrl = /^https?:\/\/(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?$/i;
  if (url && !localUrl.test(url)) return url;
  if (hostname.endsWith(".vercel.app")) return "https://yanashri-backend.onrender.com";
  if (url === "") return ""; // Explicit same-origin Nginx configuration.
  if (loopback.test(hostname)) return url || "http://127.0.0.1:5000";
  if (/^(?:192\.168\.|10\.|172\.(?:1[6-9]|2\d|3[01])\.)/.test(hostname)) {
    return "http://" + hostname + ":5000";
  }
  return "";
}
