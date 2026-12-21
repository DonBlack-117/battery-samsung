// Llamadas a la API. Los errores llegan como { error: { code, message } }.

export class ApiError extends Error {
  constructor(status, code, message) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

// Más que el peor caso del servidor: dos llamadas de ADB de 10 s y la espera de su candado
const REQUEST_TIMEOUT_MS = 45_000;

async function getJson(path, params = {}) {
  const query = new URLSearchParams(params).toString();
  let res;
  try {
    // Un servidor colgado (ADB atorado) no debe dejar el botón cargando para siempre
    res = await fetch(query ? `${path}?${query}` : path, {
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });
  } catch (err) {
    if (err?.name === "TimeoutError") {
      throw new ApiError(
        0,
        "timeout",
        "El servidor tardó demasiado en responder.",
      );
    }
    throw new ApiError(
      0,
      "offline",
      "No se pudo conectar con el servidor. ¿Está corriendo Battery-Sam?",
    );
  }
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const err = body?.error ?? {};
    throw new ApiError(
      res.status,
      err.code ?? "http_error",
      err.message ?? `Error ${res.status} del servidor.`,
    );
  }
  if (body === null) {
    throw new ApiError(
      res.status,
      "bad_response",
      "Respuesta inválida del servidor.",
    );
  }
  return body;
}

export const api = {
  device: () => getJson("/api/device"),
  current: (model, save = true) => getJson("/api/current", { model, save }),
  renovation: (model) => getJson("/api/renovation", { model }),
  stats: (model) => getJson("/api/stats", { model }),
  history: (model, days) => getJson("/api/history", { model, days }),
  sessions: (model) => getJson("/api/sessions", { model }),
  exportUrl: (model) => `/api/export.csv?${new URLSearchParams({ model })}`,
};
