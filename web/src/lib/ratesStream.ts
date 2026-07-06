import type { RatesSseHandler } from "@/types/rates";

const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

function authHeaders(token?: string | null): HeadersInit {
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  return headers;
}

async function parseSseChunk(
  chunk: string,
  onEvent: RatesSseHandler,
): Promise<void> {
  const blocks = chunk.split("\n\n").filter(Boolean);
  for (const block of blocks) {
    let eventName = "message";
    let dataLine = "";
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) eventName = line.slice(6).trim();
      if (line.startsWith("data:")) dataLine = line.slice(5).trim();
    }
    if (!dataLine) continue;
    try {
      const payload = JSON.parse(dataLine) as Parameters<RatesSseHandler>[1];
      if (eventName === "progress" || eventName === "complete" || eventName === "error") {
        onEvent(eventName, payload);
      }
    } catch {
      // ignore malformed chunks
    }
  }
}

export async function consumeRatesSse(
  response: Response,
  onEvent: RatesSseHandler,
): Promise<void> {
  const reader = response.body?.getReader();
  if (!reader) throw new Error("No response body");

  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lastDoubleNewline = buffer.lastIndexOf("\n\n");
    if (lastDoubleNewline === -1) continue;
    const complete = buffer.slice(0, lastDoubleNewline + 2);
    buffer = buffer.slice(lastDoubleNewline + 2);
    await parseSseChunk(complete, onEvent);
  }
  if (buffer.trim()) {
    await parseSseChunk(buffer, onEvent);
  }
}

export async function ratesPostSse(
  path: string,
  token: string | null,
  init: RequestInit,
  onEvent: RatesSseHandler,
): Promise<void> {
  const headers = new Headers(init.headers);
  const auth = authHeaders(token);
  Object.entries(auth).forEach(([key, value]) => headers.set(key, value as string));

  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    headers,
    credentials: "include",
  });

  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `Request failed (${response.status})`);
  }

  await consumeRatesSse(response, onEvent);
}

export async function ratesQuoteImmediateStream(
  token: string | null,
  file: File,
  carrierFilter: string,
  onEvent: RatesSseHandler,
): Promise<void> {
  const form = new FormData();
  form.append("file", file);
  form.append("carrierFilter", carrierFilter);
  await ratesPostSse("/api/rates/quote/immediate", token, { method: "POST", body: form }, onEvent);
}

export async function ratesReplaceMasterStream(
  token: string | null,
  file: File,
  onEvent: RatesSseHandler,
): Promise<void> {
  const form = new FormData();
  form.append("file", file);
  await ratesPostSse("/api/rates/master", token, { method: "POST", body: form }, onEvent);
}

export async function ratesWeeklyQuoteStream(
  token: string | null,
  carrierFilter: string,
  onEvent: RatesSseHandler,
): Promise<void> {
  const params = new URLSearchParams({ carrierFilter });
  await ratesPostSse(`/api/rates/quote/weekly?${params}`, token, { method: "POST" }, onEvent);
}
