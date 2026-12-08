import { auth } from "./firebase.js";

const BASE_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export class ApiError extends Error {
  constructor(message, status, code) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

// FastAPI errors come in three shapes:
//   {detail: "text"}                          (HTTPException with a string)
//   {detail: {error_code, message}}           (our statement errors)
//   {detail: [{loc, msg, ...}]}               (request validation, HTTP 422)
function readError(data, status) {
  const detail = data?.detail;
  if (typeof detail === "string") return { message: detail, code: undefined };
  if (Array.isArray(detail)) {
    return { message: detail.map((d) => d.msg).join(", "), code: "validation_error" };
  }
  if (detail && typeof detail === "object") {
    return { message: detail.message ?? `Request failed (${status})`, code: detail.error_code };
  }
  return { message: `Request failed (${status})`, code: undefined };
}

async function request(path, { method = "GET", body, formData } = {}) {
  const user = auth.currentUser;
  if (!user) throw new ApiError("You are not signed in.", 401, "not_signed_in");

  // getIdToken() hands back a fresh token when the old one has expired,
  // so the 1-hour token expiry from Swagger testing is not a problem here.
  const token = await user.getIdToken();

  const headers = { Authorization: `Bearer ${token}` };
  let payload;
  if (formData) {
    payload = formData; // the browser sets the multipart boundary itself
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  let res;
  try {
    res = await fetch(`${BASE_URL}${path}`, { method, headers, body: payload });
  } catch {
    throw new ApiError("Cannot reach the server. Is the backend running?", 0, "network_error");
  }

  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const { message, code } = readError(data, res.status);
    throw new ApiError(message, res.status, code);
  }
  return data;
}

export const api = {
  syncUser: () => request("/users/sync", { method: "POST" }),

  listTransactions: () => request("/transactions"),
  classifyTransaction: (id, category, applyToExisting) =>
    request(`/transactions/${id}/classify`, {
      method: "PUT",
      body: { category, apply_to_existing: applyToExisting },
    }),

  listStatements: () => request("/statements"),
  uploadStatement: ({ file, password, bankName }) => {
    const form = new FormData();
    form.append("file", file);
    form.append("password", password);
    form.append("bank_name", bankName);
    form.append("debug_raw_text", "false");
    return request("/statements/upload", { method: "POST", formData: form });
  },
};
