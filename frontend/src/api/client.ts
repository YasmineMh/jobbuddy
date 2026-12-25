/**
 * Typed API client. Paths, query parameters, bodies and responses all come from schema.d.ts,
 * which `npm run gen:api` generates from the FastAPI models (src/jobbuddy/api/schemas.py).
 */
import createClient, { type Middleware } from 'openapi-fetch'
import type { components, paths } from './schema'

export type Schemas = components['schemas']

/** Write requests carry X-Job-Buddy: 1, which the server requires (a cross-site page cannot send it). */
const writeHeader: Middleware = {
  onRequest({ request }) {
    if (request.method !== 'GET') request.headers.set('X-Job-Buddy', '1')
    return request
  },
}

export const client = createClient<paths>({ baseUrl: '' })
client.use(writeHeader)

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

/** Unwrap an openapi-fetch result: return the data or throw the server's {"error": "..."} message. */
export async function unwrap<T>(
  p: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  const { data, error, response } = await p
  if (error !== undefined || !response.ok) {
    const msg =
      error && typeof error === 'object' && 'error' in error
        ? String((error as { error: unknown }).error)
        : response.statusText || `HTTP ${response.status}`
    throw new ApiError(msg, response.status)
  }
  return data as T
}
