// Every call to Rudcon's API goes through `api`, so every failure arrives as an ApiError
// with a message in plain words (docs/SPEC.md, section 9). The server's error shape is
// described in src/rudcon/errors.py.

export interface ErrorAction {
  label: string;
  to: string;
}

export class ApiError extends Error {
  readonly code: string;
  readonly retry: boolean;
  readonly action?: ErrorAction;

  constructor(code: string, message: string, retry: boolean, action?: ErrorAction) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.retry = retry;
    this.action = action;
  }
}

interface ErrorBody {
  error?: { code?: string; message?: unknown; retry?: boolean; action?: ErrorAction };
}

export async function api<T>(
  path: string,
  options: { method?: string; body?: unknown } = {},
): Promise<T> {
  const isForm = options.body instanceof FormData;
  const isJson = options.body !== undefined && !isForm;
  let response: Response;
  try {
    response = await fetch(path, {
      method: options.method ?? "GET",
      headers: {
        Accept: "application/json",
        ...(isJson ? { "Content-Type": "application/json" } : {}),
      },
      body: isForm ? (options.body as FormData) : isJson ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiError(
      "unreachable",
      "Rudcon's server is not answering. Check the terminal where you started Rudcon, then try again.",
      true,
    );
  }
  if (response.status === 204) {
    return undefined as T;
  }
  const text = await response.text();
  let data: unknown;
  try {
    data = text ? JSON.parse(text) : undefined;
  } catch {
    data = undefined;
  }
  if (response.ok) {
    if (data === undefined) {
      throw new ApiError("unreadable", "Rudcon answered with something this screen cannot read.", true);
    }
    return data as T;
  }
  const error = (data as ErrorBody | undefined)?.error;
  if (error && typeof error.message === "string") {
    throw new ApiError(error.code ?? "error", error.message, Boolean(error.retry), error.action);
  }
  throw new ApiError(
    "unexplained",
    `Rudcon answered with an error it did not explain (HTTP ${response.status}).`,
    response.status >= 500,
  );
}

export function asApiError(error: unknown): ApiError {
  if (error instanceof ApiError) {
    return error;
  }
  const message = error instanceof Error ? error.message : String(error);
  return new ApiError("screen", `This screen ran into a problem: ${message}`, true);
}

// Sends a screen's failure to Rudcon's log. A failure to report is ignored: the screen has
// already said what went wrong.
export function reportScreenError(error: Error, componentStack: string): void {
  api("/api/client-errors", {
    method: "POST",
    body: {
      message: String(error.message).slice(0, 2000),
      stack: `${error.stack ?? ""}\n${componentStack}`.slice(0, 8000),
      path: window.location.pathname.slice(0, 500),
    },
  }).catch(() => undefined);
}
