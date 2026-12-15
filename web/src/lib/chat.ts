export type Usage = {
  tokens_used: number;
  model: string;
  latency_ms: number;
  cost_usd: number;
};

/** A document chunk the answer was grounded in. `n` is the [n] marker used in the text. */
export type Source = {
  n: number;
  source: string;
  chunk_index: number;
  start: number;
  score: number;
  text: string;
};

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  usage?: Usage;
  sources?: Source[];
  error?: string;
};

/** "auto" means: send no effort and let the model decide. */
export type EffortChoice = "auto" | "minimal" | "low" | "medium" | "high";

export type ModelInfo = {
  id: string;
  input_per_1k: number | null;
  output_per_1k: number | null;
  efforts: string[];
};

export type SSEEvent =
  | { event: "sources"; data: { sources: Source[] } }
  | { event: "token"; data: { text: string } }
  | { event: "usage"; data: Usage }
  | { event: "error"; data: { message: string; code: number } }
  | { event: "done"; data: Record<string, never> };

/** Parse a Server-Sent Events stream into typed events. */
export async function* readSSE(stream: ReadableStream<Uint8Array>): AsyncGenerator<SSEEvent> {
  const reader = stream.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");

      let boundary: number;
      while ((boundary = buffer.indexOf("\n\n")) !== -1) {
        const frame = buffer.slice(0, boundary);
        buffer = buffer.slice(boundary + 2);

        let event = "message";
        let data = "";
        for (const line of frame.split("\n")) {
          if (line.startsWith("event:")) event = line.slice(6).trim();
          else if (line.startsWith("data:")) data += line.slice(5).trim();
        }
        if (data) yield { event, data: JSON.parse(data) } as SSEEvent;
      }
    }
  } finally {
    reader.releaseLock();
  }
}

export type IngestResult = {
  doc_id: string;
  source: string;
  chunks: number;
  chunk_size: number;
  chunk_overlap: number;
};

/** Message for a failed /api/ingest call, including FastAPI validation details. */
export async function ingestErrorMessage(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
    const first = Array.isArray(body.detail) ? body.detail[0] : undefined;
    if (first?.msg) return String(first.msg);
  } catch {
    // fall through
  }
  return `Upload failed (${res.status})`;
}

/** Best-effort, human-readable message for a failed HTTP response. */
export async function errorMessage(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) {
      return "That conversation is too long or invalid. Start a new chat.";
    }
  } catch {
    // fall through
  }
  return `Request failed (${res.status})`;
}
